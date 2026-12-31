"""Lower typed, monomorphized Rattle MIR to LLVM 18 IR.

Rattle locals retain their layout; LLVM SROA/mem2reg constructs SSA.
No translation of machine instructions. Unsupported application MIR is fatal.
"""

from mir import ops, read
from mir_opt import optimize
import re


def signed(t):
    return t == "Isize" or t.startswith("Int(I")


def fp(t):
    return t.startswith(("Float", "MaybeNan"))


def width(t):
    if t == "Unit":
        return 0
    if t == "Bool":
        return 8
    m = re.search(r"(\d+)", t)
    if m:
        return int(m[1])
    if t in ("Usize", "Isize", "RawPointer", "NonNull", "Pointer"):
        return 64
    raise ValueError(t)


def local(x):
    return x[5:-1] if x.startswith("Copy(") else None


def const(x):
    return int(x.rsplit(", ", 1)[1][:-1])


def ft(n):
    return {32: "float", 64: "double"}[n]


class Module:
    def __init__(self, path, optimize_mir=True):
        self.fs, self.names, self.syms, self.lens = read(path)
        self.optimized = optimize_mir
        self.stats = optimize(self.fs, self.names) if optimize_mir else {}
        self.decls = set()
        self.bridges = set()
        self.globals = set()
        if "0" not in self.fs:
            raise ValueError("entry not from project crate")
        for i, name in self.names.items():
            if name.startswith(path.name + "::") and i not in self.fs:
                raise ValueError(("unlowered function", name))

    def emit(self):
        bodies = [Lower(self, f).emit() for f in self.fs.values()]
        return "\n".join(
            [
                'target triple = "aarch64-unknown-linux-gnu"',
                'attributes #0 = { nounwind "target-features"="+neon,+fp-armv8,+reserve-x26,+reserve-x27,+reserve-x28" }',
                *sorted(self.decls),
                *bodies,
                "",
            ]
        )


class Lower:
    def __init__(self, m, f):
        self.m = m
        self.f = f
        self.h = f["homes"]
        self.seq = 0
        self.lines = []
        self.slots = []
        self.blocks = []
        self.exits = []
        self.dead = False

    def new(self, p="v"):
        self.seq += 1
        return p + str(self.seq)

    def ins(self, s):
        self.lines.append("  " + s)

    def tmp(self, rhs):
        v = "%" + self.new()
        self.ins(f"{v} = {rhs}")
        return v

    def end(self, op):
        if not self.dead:
            self.ins(op)
        self.dead = True

    def jump(self, l):
        self.end("br label %" + l)

    def label(self, l):
        self.jump(l)
        self.lines.append(l + ":")
        self.dead = False

    def bits(self, d):
        return 8 * self.h[d][0]

    def typ(self, x):
        l = local(x)
        return self.h[l][2] if l is not None else x.split("(", 1)[1].split(",")[0]

    def size(self, x):
        l = local(x)
        return self.bits(l) if l is not None else width(self.typ(x))

    def cv(self, v, a, b, sg=False):
        if a == b:
            return v
        if not a:
            return "0"
        op = "trunc" if a > b else "sext" if sg else "zext"
        return self.tmp(f"{op} i{a} {v} to i{b}")

    def scalar_float(self, n, ptr):
        if (
            self.m.optimized
            and n in (32, 64)
            and ptr.startswith("%l")
            and ptr[2:] in self.h
        ):
            size, _, ty = self.h[ptr[2:]]
            return size * 8 == n and fp(ty)
        return False

    def load(self, n, ptr):
        if not n:
            return "0"
        if self.scalar_float(n, ptr):
            val = self.tmp(f"load {ft(n)}, ptr {ptr}, align 1")
            return self.tmp(f"bitcast {ft(n)} {val} to i{n}")
        return self.tmp(f"load i{n}, ptr {ptr}, align 1")

    def val(self, x, n=None, sg=False):
        l = local(x)
        a = self.size(x)
        v = str(const(x)) if l is None else self.load(a, "%l" + l)
        return v if n is None else self.cv(v, a, n, sg)

    def ptr(self, x):
        return self.tmp("inttoptr i64 " + self.val(x, 64) + " to ptr")

    def gep(self, p, k):
        return p if str(k) == "0" else self.tmp(f"getelementptr i8, ptr {p}, i64 {k}")

    def store(self, ptr, n, v):
        if self.scalar_float(n, ptr):
            val = self.tmp(f"bitcast i{n} {v} to {ft(n)}")
            self.ins(f"store {ft(n)} {val}, ptr {ptr}, align 1")
            return
        if n:
            self.ins(f"store i{n} {v}, ptr {ptr}, align 1")

    def set(self, d, v, n=None):
        b = self.bits(d)
        if b:
            self.store("%l" + d, b, v if n is None else self.cv(v, n, b))

    def copy(self, dst, src, n):
        if n <= 0:
            return
        if n <= 16:
            self.store(dst, n * 8, self.load(n * 8, src))
        else:
            self.mem("memmove", dst, src, str(n))

    def put(self, ptr, x):
        l = local(x)
        if l is None:
            self.store(ptr, self.size(x), str(const(x)))
        else:
            self.copy(ptr, "%l" + l, self.h[l][0])

    def mem(self, op, dst, src, n):
        fill = op == "memset"
        ty = "i8" if fill else "ptr"
        fn = "@llvm." + op + (".p0.i64" if fill else ".p0.p0.i64")
        self.m.decls.add(f"declare void {fn}(ptr, {ty}, i64, i1 immarg)")
        self.ins(f"call void {fn}(ptr {dst}, {ty} {src}, i64 {n}, i1 false)")

    def overflow(self, op, a, b, n, sg):
        ty = f"i{n}"
        fn = "@llvm." + ("s" if sg else "u") + op + ".with.overflow." + ty
        t = "{ " + ty + ", i1 }"
        self.m.decls.add(f"declare {t} {fn}({ty}, {ty})")
        z = self.tmp(f"call {t} {fn}({ty} {a}, {ty} {b})")
        return tuple(self.tmp(f"extractvalue {t} {z}, {i}") for i in range(2))

    def binary(self, d, s, x, y):
        op, t = s[7:].split(", ")[:2]
        mode = op.split("(")[0]
        n = self.size(x)
        sg = signed(t)
        sign = "s" if sg else "u"
        a = self.val(x)
        b = self.val(y, n)
        ty = f"i{n}"
        cmp = mode in ("Lt", "Gt", "Le", "Ge", "Eq", "Ne")
        if fp(t):
            r = ft(n)
            a = self.tmp(f"bitcast {ty} {a} to {r}")
            b = self.tmp(f"bitcast {ty} {b} to {r}")
            if cmp:
                pred = "une" if mode == "Ne" else "o" + mode.lower()
                return self.set(d, self.tmp(f"fcmp {pred} {r} {a}, {b}"), 1)
            if mode not in ("Add", "Sub", "Mul", "Div", "Rem"):
                raise ValueError(s)
            z = self.tmp(f"f{mode.lower()} {r} {a}, {b}")
            return self.set(d, self.tmp(f"bitcast {r} {z} to {ty}"))
        if cmp:
            pred = ("" if mode in ("Eq", "Ne") else sign) + mode.lower()
            return self.set(d, self.tmp(f"icmp {pred} {ty} {a}, {b}"), 1)
        if mode in ("Min", "Max") or "Saturating" in op:
            if mode == "Mul":
                if sg:
                    raise ValueError(s)
                v, f = self.overflow("mul", a, b, n, False)
                return self.set(d, self.tmp(f"select i1 {f}, {ty} -1, {ty} {v}"))
            fn = (
                "@llvm."
                + sign
                + mode.lower()
                + (".sat" if "Saturating" in op else "")
                + "."
                + ty
            )
            self.m.decls.add(f"declare {ty} {fn}({ty}, {ty})")
            return self.set(d, self.tmp(f"call {ty} {fn}({ty} {a}, {ty} {b})"))
        if mode in ("Shl", "Shr"):
            b = self.tmp(f"and {ty} {b}, {n - 1}")
        op = {
            "Add": "add",
            "Sub": "sub",
            "Mul": "mul",
            "Div": sign + "div",
            "Rem": sign + "rem",
            "BitAnd": "and",
            "BitOr": "or",
            "BitXor": "xor",
            "Shl": "shl",
            "Shr": "ashr" if sg else "lshr",
        }[mode]
        if op in ("sdiv", "srem"):
            # Preserve the wrapped signed minimum / -1 case without LLVM poison.
            minus = self.tmp(f"icmp eq {ty} {b}, -1")
            safe = self.tmp(f"select i1 {minus}, {ty} 1, {ty} {b}")
            z = self.tmp(f"{op} {ty} {a}, {safe}")
            if op == "sdiv":
                neg = self.tmp(f"sub {ty} 0, {a}")
                z = self.tmp(f"select i1 {minus}, {ty} {neg}, {ty} {z}")
        else:
            z = self.tmp(f"{op} {ty} {a}, {b}")
        self.set(d, z)

    def assign(self, d, s):
        args = ops(s)
        kind = s.split("(")[0]
        x = args[0]
        n = self.bits(d)
        if kind == "Binary":
            return self.binary(d, s, *args)
        if kind in ("Operand", "ChooseBits", "BitCast") or s.startswith(
            "Intrinsic(Transmute"
        ):
            return self.put("%l" + d, x)
        if kind == "Unary":
            op, t = s[6:].split(", ")[:2]
            a = self.val(x)
            if op == "Neg" and fp(t):
                # Toggle only the sign bit, including for +/- zero.
                ft(n)
                v = self.tmp(f"xor i{n} {a}, {1 << (n - 1)}")
            elif op == "Neg":
                v = self.tmp(f"sub i{n} 0, {a}")
            elif op == "Not":
                v = self.tmp(f"xor i{n} {a}, " + ("1" if t == "Bool" else "-1"))
            elif op == "LeadingZeros":
                b = self.size(x)
                self.m.decls.add(f"declare i{b} @llvm.ctlz.i{b}(i{b}, i1 immarg)")
                v = self.cv(
                    self.tmp(f"call i{b} @llvm.ctlz.i{b}(i{b} {a}, i1 false)"), b, n
                )
            else:
                raise ValueError(s)
            return self.set(d, v)
        if kind.endswith("Cast"):
            src, dst = s.rsplit(", " + x, 1)[0].split("(", 1)[1].split(", ")[-2:]
            b = self.size(x)
            a = self.val(x)
            if fp(src) and not fp(dst):
                f = ft(b)
                a = self.tmp(f"bitcast i{b} {a} to {f}")
                fn = "@llvm.fpto" + ("si" if signed(dst) else "ui") + f".sat.i{n}.f{b}"
                self.m.decls.add(f"declare i{n} {fn}({f})")
                return self.set(d, self.tmp(f"call i{n} {fn}({f} {a})"))
            if fp(dst) and not fp(src):
                f = ft(n)
                op = "sitofp" if signed(src) else "uitofp"
                z = self.tmp(f"{op} i{b} {a} to {f}")
                return self.set(d, self.tmp(f"bitcast {f} {z} to i{n}"))
            if fp(src) and b != n:
                raise ValueError(s)
            return self.set(d, self.cv(a, b, n, signed(src)))
        if kind != "Intrinsic":
            raise ValueError(s)
        op = re.match(r"Intrinsic\((\w+)", s)[1]
        if op in ("Addr", "WithAddr"):
            return self.set(d, self.val(args[-1], n))
        if op == "Repeat":
            if self.size(x) != 8 and (local(x) != None or const(x) != 0):
                raise ValueError(s)
            return self.mem("memset", "%l" + d, self.val(x, 8), str(n // 8))
        if op in ("Wait", "Wake"):
            if op == "Wake" and len(args) == 1:
                args += ["Constant(Int(U32), 4294967295)"]
            if op == "Wait":
                args[2:2] = ["Constant(Usize, " + str(int(len(args) > 2)) + ")"]
            return self.call(d, "6_" + ("7" if op == "Wait" else "8") + "_0", args)
        p = self.ptr(x)
        order = "seq_cst" if "SeqCst" in s else "acq_rel"
        if op == "AtomicStore":
            k = self.size(args[1])
            v = self.val(args[1])
            return self.ins(f"store atomic i{k} {v}, ptr {p} seq_cst, align {k // 8}")
        if op == "AtomicLoad":
            v = self.tmp(f"load atomic i{n}, ptr {p} seq_cst, align {n // 8}")
        elif op == "CompareExchange":
            a, b = map(self.val, args[1:])
            z = self.tmp(f"cmpxchg ptr {p}, i{n} {a}, i{n} {b} {order} acquire")
            v = self.tmp(f"extractvalue {{ i{n}, i1 }} {z}, 0")
        elif op == "Swap":
            v = self.tmp(f"atomicrmw xchg ptr {p}, i{n} {self.val(args[1])} {order}")
        else:
            raise ValueError(s)
        self.set(d, v)

    def call(self, d, key, args):
        if len(args) > 6:
            raise ValueError("stack call")
        vals = []
        for x in args:
            l = local(x)
            if l is not None and not self.h[l][1]:
                vals.append(self.tmp(f"ptrtoint ptr %l{l} to i64"))
            else:
                vals.append(self.val(x, 64))
        vals += ["0"] * (6 - len(vals))
        p = "null" if self.h[d][1] else "%l" + d
        arg = ", ".join("i64 " + v for v in vals) + f", ptr {p}, i64 %tls"
        if key.startswith("1_") and key.split("_")[1] in self.m.fs:
            fn = "@guard" + key.split("_")[1]
            self.m.decls.add(
                f"declare dso_local i64 {fn}(i64, i64, i64, i64, i64, i64, ptr, i64)"
            )
        else:
            fn = "@bridge" + key
            self.m.bridges.add(key)
            self.m.decls.add(
                f"declare dso_local i64 {fn}(i64, i64, i64, i64, i64, i64, ptr, i64)"
            )
        v = self.tmp(f"call i64 {fn}({arg})")
        if self.h[d][1]:
            self.set(d, v, 64)

    def statement(self, t, s):
        if t in ("batch", "gather"):
            from mir_copy import emit

            return emit(self, s, t == "gather")
        if t == "range_if":
            from mir_loops import emit_range

            if self.dead:
                self.label(self.new("dead"))
            q = emit_range(self, s)
            end, yes, no = self.new("end"), self.new("yes"), self.new("no")
            self.end(f"br i1 {q}, label %{yes}, label %{no}")
            self.label(yes)
            self.blocks.append(("if", end, no))
            return
        d, _, z = s.partition(" ")
        args = ops(s)
        if t in ("else", "case", "default", "done"):
            kind, end, other = self.blocks[-1]
            if t == "done":
                self.blocks.pop()
                if kind in ("block", "loop"):
                    self.exits.pop()
                if kind == "loop":
                    self.jump(other)
                if kind == "switch":
                    pos, head, arms = other
                    self.lines[pos] = head + " ".join(arms) + " ]"
                self.label(end)
            elif t == "else":
                self.jump(end)
                self.label(other)
            else:
                self.jump(end)
                if t == "default":
                    self.label(end + "def")
                else:
                    l = self.new("arm")
                    self.label(l)
                    for k in re.findall(r"\d+", s):
                        other[2].append(f"i64 {k}, label %{l}")
            return
        if self.dead:
            self.label(self.new("dead"))
        if t in ("block", "loop", "if", "switch"):
            end = self.new("end")
            other = None
            if t == "if":
                a = self.val(s)
                q = self.tmp(f"icmp ne i{self.size(s)} {a}, 0")
                yes = self.new("yes")
                other = self.new("no")
                self.end(f"br i1 {q}, label %{yes}, label %{other}")
                self.label(yes)
            elif t == "switch":
                a = self.val(s, 64)
                other = (len(self.lines), f"  switch i64 {a}, label %{end}def [ ", [])
                self.end("switch")
            elif t == "loop":
                other = self.new("loop")
                self.label(other)
                self.exits.append(other)
            else:
                self.exits.append(end)
            self.blocks.append((t, end, other))
            return
        if t == "exit":
            return self.jump(self.exits[-1 - int(d)])
        if t == "ret":
            if not self.f["word"] and self.f["size"]:
                self.put("%result", s)
            a = self.val(s, 64) if self.f["word"] else "0"
            return self.end("ret i64 " + a)
        if t in ("trap", "abort"):
            if t == "abort":
                k = "6_" + ("2" if s == "UserAbort" else "3") + "_0"
                self.m.bridges.add(k)
                self.m.decls.add(
                    f"declare dso_local i64 @bridge{k}(i64, i64, i64, i64, i64, i64, ptr, i64)"
                )
                self.ins(
                    f"call i64 @bridge{k}(i64 0,i64 0,i64 0,i64 0,i64 0,i64 0,ptr null,i64 %tls)"
                )
            self.m.decls.add("declare void @llvm.trap()")
            self.ins("call void @llvm.trap()")
            return self.end("unreachable")
        if t == "set":
            return self.assign(d, z)
        if t == "call":
            return self.call(d, z.split()[0], args)
        if t == "lit":
            return self.set(d, z)
        if t in ("tls", "symbol"):
            k = z.split()[0]
            self.m.globals.add(k)
            self.m.decls.add(f"@item{k} = external dso_local global i8")
            a = self.tmp(f"ptrtoint ptr @item{k} to i64")
            off = "%tls" if t == "tls" else z.split()[1]
            return self.set(d, self.tmp(f"add i64 {a}, {off}"))
        if t == "slot":
            size, align = map(int, z.split())
            name = "%" + self.new("slot")
            self.slots.append(
                f"  {name} = alloca i8, i64 {max(1, size)}, align {max(1, align)}"
            )
            return self.set(d, self.tmp(f"ptrtoint ptr {name} to i64"))
        if t == "tag":
            off, size, v = z.split()
            return self.store(self.gep("%l" + d, off), int(size) * 8, v)
        if t == "field":
            return self.put(self.gep("%l" + d, z.split()[0]), args[0])
        if t == "extract":
            src = local(args[0])
            if src is None:
                raise ValueError(s)
            return self.copy("%l" + d, self.gep("%l" + src, z.split()[0]), self.h[d][0])
        if t == "base":
            self.p = self.ptr(s)
            return
        if t == "local":
            self.p = "%l" + local(s)
            return
        if t == "offset":
            self.p = self.gep(self.p, d)
            return
        if t == "index":
            i = self.val(z, 64)
            self.p = self.gep(self.p, self.tmp(f"mul i64 {i}, {d}"))
            return
        if t == "addr":
            return self.set(d, self.tmp(f"ptrtoint ptr {self.p} to i64"))
        if t == "load":
            return self.copy("%l" + d, self.p, self.h[d][0])
        if t == "store":
            return self.put(self.p, s)
        if t == "variant":
            off, w, default, tags = z.split(" ", 3)
            n = 8 * int(w)
            v = default
            if n:
                raw = self.load(n, self.gep(self.p, off))
                b = self.bits(d)
                for i, k in enumerate(re.findall(r"Some\(\d+\)|None", tags)):
                    if k == "None":
                        continue
                    q = self.tmp(f"icmp eq i{n} {raw}, {k[5:-1]}")
                    v = self.tmp(f"select i1 {q}, i{b} {i}, i{b} {v}")
            return self.set(d, v)
        if t == "wide":
            op, o, f = z.split()[:3]
            x, y = args
            n = self.size(x)
            if op == "BoundedMul":
                if n != 64:
                    raise ValueError("expected signed i64 dot product")
                a, b = self.val(x), self.val(y)
                v = self.tmp(f"mul i64 {a}, {b}")
                # Modular translation of [-2**30+1, 2**30-1] to [0, 2**31-2].
                flags = []
                for term in (a, b):
                    u = self.tmp(f"add i64 {term}, 1073741823")
                    flags.append(self.tmp(f"icmp ugt i64 {u}, 2147483646"))
                flag = self.tmp(f"or i1 {flags[0]}, {flags[1]}")
                self.store(self.gep("%l" + d, o), n, v)
                self.store(self.gep("%l" + d, f), 8, self.cv(flag, 1, 8))
                return
            if op == "ProvenMul":
                a, b = self.val(x), self.val(y)
                v = self.tmp(f"mul i{n} {a}, {b}")
                self.store(self.gep("%l" + d, o), n, v)
                self.store(self.gep("%l" + d, f), 8, "0")
                return
            assert op == "OverflowingMul" and n == self.size(y)
            v, flag = self.overflow(
                "mul", self.val(x), self.val(y), n, signed(self.typ(x))
            )
            self.store(self.gep("%l" + d, o), n, v)
            self.store(self.gep("%l" + d, f), 8, self.cv(flag, 1, 8))
            return
        if t == "bulk":
            op = z.split()[0]
            a, b, c = args
            n = self.val(c, 64)
            if op == "FillBytes":
                return self.mem("memset", self.ptr(a), self.val(b, 8), n)
            if op == "CompareBytes":
                self.m.decls.add("declare dso_local i32 @memcmp(ptr,ptr,i64)")
                v = self.tmp(
                    f"call i32 @memcmp(ptr {self.ptr(a)}, ptr {self.ptr(b)}, i64 {n})"
                )
                return self.set(d, v, 32)
            if op in ("CopyBytes", "CopyNonoverlapping"):
                return self.mem(
                    "memcpy" if op == "CopyNonoverlapping" else "memmove",
                    self.ptr(a),
                    self.ptr(b),
                    n,
                )
        raise ValueError((t, s))

    def emit(self):
        f = self.f
        params = ", ".join(f"i64 %a{i}" for i in range(6)) + ", ptr %result, i64 %tls"
        head = [
            f"; {f['name']}",
            f"define dso_local i64 @fn{f['id']}({params}) #0 {{",
            "entry:",
        ]
        for l, (n, _, _) in self.h.items():
            if self.scalar_float(8 * n, "%l" + l):
                head.append(f"  %l{l} = alloca {ft(8 * n)}, align 16")
            else:
                head.append(f"  %l{l} = alloca i8, i64 {max(n, 1)}, align 16")
        for i in range(f["params"]):
            d = str(i)
            n, w, _ = self.h[d]
            if w:
                self.set(d, f"%a{i}", 64)
            else:
                self.copy("%l" + d, self.tmp(f"inttoptr i64 %a{i} to ptr"), n)
        for i, (t, s) in enumerate(f["body"]):
            try:
                self.statement(t, s)
            except Exception as e:
                raise RuntimeError((f["name"], i, t, s)) from e
        if self.blocks:
            raise ValueError("unterminated MIR block")
        self.end("unreachable")
        return "\n".join(head + self.slots + self.lines + ["}"])


if __name__ == "__main__":
    from pathlib import Path
    import sys

    for k in sys.argv[1:]:
        p = Path("work") / k
        m = Module(p)
        (p / "code.ll").write_text(m.emit())
        print(k, len(m.fs), len(m.bridges))
