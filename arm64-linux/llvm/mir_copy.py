"""Strip-mine little-endian scalar-to-byte appends up to the next resize.
Recognize only the inlined library's fully checked straight copy path.
"""

import re
from mir import ops
from mir_loops import need, Skip, ends


def recognize(f, b, after, names):
    # Match the path where one element is in bounds and the output has
    # space. Dead allocation and panic arms stay in the original loop.
    need(60 < len(b) < 240 and all(isinstance(s, str) for t, s in b))
    end = ends(b)
    i = 1

    def take(tag, pattern=None):
        nonlocal i
        need(i < len(b) and b[i][0] == tag)
        s = b[i][1]
        i += 1
        if pattern is None:
            return s
        m = re.fullmatch(pattern, s)
        need(m)
        return m.groups()

    def exact(t, s=""):
        take(t, re.escape(s))

    def ignore_slots():
        while i < len(b) and b[i][0] == "slot":
            take("slot")

    def only_true(test):
        j = end[i]
        exact("if", f"Copy({test})")
        return j

    def only_false(test):
        nonlocal i
        j = only_true(test)
        need(b[j - 1][0] == "else")
        i = j + 1

    def empty():
        exact("block")
        ignore_slots()
        exact("exit", "0")
        exact("done")

    cmp, iv, limit = take(
        "set", r"(\d+) Binary\(Lt, Usize, Copy\((\d+)\), Copy\((\d+)\)\)"
    )
    exact("if", f"Copy({cmp})")
    exact("else")
    exact("exit", "1")
    exact("done")
    (idx,) = take("set", rf"(\d+) Operand\(Copy\({iv}\)\)")
    exact("set", f"{iv} Binary(Add(Wrapping), Usize, Copy({iv}), Constant(Usize, 1))")
    tmp, width = take("slot", r"(\d+) ([248]) 1")
    test, bound = take(
        "set", rf"(\d+) Binary\(Ge, Usize, Copy\({idx}\), Copy\((\d+)\)\)"
    )
    only_false(test)
    (src,) = take("base", r"Copy\((\d+)\)")
    exact("index", width + " Copy(" + idx + ")")
    value = take("load")
    need(f["homes"][value][0] == int(width))
    if b[i][0] == "set":
        (cast,) = take(
            "set", rf"(\d+) (?:BitCast|TruncatingCast)\(.+, Copy\({value}\)\)"
        )
        value = cast
    (buf,) = take("slot", rf"(\d+) {width} 1")
    (zero,) = take(
        "set", r"(\d+) Intrinsic\(Repeat\(Term\(\d+\)\), \[Constant\(Int\(U8\), 0\)\]\)"
    )
    for x in (zero, value):
        exact("base", f"Copy({buf})")
        exact("store", f"Copy({x})")
    (endian,) = take("field", r"(\d+) 0 Constant\(Int\(U8\), 1\)")
    exact("field", f"{endian} 1 Constant(Int(U8), 0)")
    (word,) = take(
        "set",
        rf"(\d+) Intrinsic\(Transmute\(Term\(\d+\), Int\(U16\)\), \[Copy\({endian}\)\]\)",
    )
    (native,) = take(
        "set",
        rf"(\d+) Binary\(Eq, Int\(U16\), Copy\({word}\), Constant\(Int\(U16\), 1\)\)",
    )
    j = only_true(native)
    exact("base", f"Copy({buf})")
    loaded = take("load")
    exact("else")
    i = j + 1
    exact("base", f"Copy({tmp})")
    exact("store", f"Copy({loaded})")
    exact("block")
    ignore_slots()
    outer = end[i]
    exact("block")
    ignore_slots()
    empty()

    def alias():
        return take("set", r"(\d+) Operand\(Copy\((\d+)\)\)")

    dp, dst = alias()
    dc, cap = alias()
    free, length = take(
        "set", rf"(\d+) Binary\(Sub\(Strict\), Usize, Copy\({cap}\), Copy\((\d+)\)\)"
    )
    (grow,) = take(
        "set", rf"(\d+) Binary\(Lt, Usize, Copy\({free}\), Constant\(Usize, {width}\)\)"
    )
    only_false(grow)
    (new,) = take(
        "set",
        rf"(\d+) Binary\(Add\(Strict\), Usize, Copy\({length}\), Constant\(Usize, {width}\)\)",
    )
    ignore_slots()
    exact("base", f"Copy({dp})")
    exact("index", f"1 Copy({length})")
    addr = take("addr")
    (span,) = take(
        "set",
        rf"(\d+) Binary\(Sub\(Strict\), Usize, Copy\({new}\), Copy\((?:{length})\)\)",
    )
    exact("block")
    (diff,) = take(
        "set", rf"(\d+) Binary\(Ne, Usize, Copy\({span}\), Constant\(Usize, {width}\)\)"
    )
    only_false(diff)
    take(
        "bulk",
        rf"\d+ CopyNonoverlapping \[Copy\({addr}\), Copy\({tmp}\), Copy\({span}\)\]",
    )
    (success,) = take("set", r"(\d+) Operand\(Constant\(Bool, 1\)\)")
    exact("done")
    only_true(success)
    empty()
    out = []
    for x in (dp, dc, new):
        y, from_ = alias()
        need(from_ == x)
        out.append(y)
    exact("exit", "0")
    i = outer + 1
    exact("exit", "0")
    exact("done")
    for a, z in zip((dst, cap, length), out):
        exact("set", f"{a} Operand(Copy({z}))")
    exact("done")
    need(i == len(b))
    extern = {iv, limit, bound, src, dst, cap, length}
    need(len({tmp, buf, endian, loaded, addr} & extern) == 0)
    need(f["homes"][endian][0] == 2 and f["homes"][word][0] == 2)
    need(len(extern) == 7 and all(f["homes"][x][0] == 8 for x in extern))
    internal = set()
    for t, s in b:
        if t in ("set", "addr", "load", "slot", "field", "bulk", "call"):
            internal.add(s.split()[0])
    need(internal.isdisjoint({limit, bound, src}))
    need(all(f["homes"][v][0] == int(width) for v in (value, loaded)))
    internal -= extern
    touched = set(re.findall(r"Copy\((\d+)\)", str(after)))
    need(not touched.intersection(internal))
    need(
        all(
            s.split()[0] not in extern
            for t, s in b
            if t in ("slot", "load", "field", "bulk", "addr", "call")
        )
    )
    return (iv, limit, bound, src, dst, cap, length, int(width))


def batch(funcs, names):
    n = 0
    for f in funcs.values():
        b = f["body"]
        match = ends(b)
        for i in reversed(range(len(b))):
            if b[i][0] != "loop":
                continue
            j = match[i]
            if not any(t == "bulk" for t, s in b[i:j]):
                continue
            try:
                spec = recognize(f, b[i : j + 1], b[j + 1 :], names)
            except (Skip, IndexError):
                continue
            b.insert(i + 1, ("batch", spec))
            n += 1
    return n


def emit(l, spec, read=False):
    iv, limit, bound, src, dst, cap, length, width = spec
    get = lambda k: l.val("Copy(" + k + ")", 64)

    def op(inst, a, b):
        return l.tmp(f"{inst} i64 {a}, {b}")

    def select(c, a, b):
        return l.tmp(f"select i1 {c}, i64 {a}, i64 {b}")

    def minimum(a, b):
        return select(op("icmp ult", a, b), a, b)

    i, n, lim, source, target, c, size = map(get, spec[:-1])
    if read:
        active, skip = l.new("readbytes"), l.new("skipbytes")
        exists = op("icmp ult", i, n)
        l.end(f"br i1 {exists}, label %{active}, label %{skip}")
        l.label(active)
        ptr = l.tmp(f"inttoptr i64 {source} to ptr")
        source = l.load(64, ptr)
        lim = op("udiv", l.load(64, l.gep(ptr, 16)), width)
    stop = minimum(n, lim)
    space = op("sub", c, size)
    count = minimum(op("sub", stop, i), space if read else op("udiv", space, width))
    total = op("mul", count, width)
    a = op("add", source, op("mul", i, width))
    b = op("add", target, op("mul", size, width) if read else size)
    cond = "true"
    for pred in [
        op("icmp ult", i, stop),
        op("icmp ule", size, c),
        op("icmp uge", count, 2),
        op("icmp uge", op("sub", a, b), total),
        op("icmp uge", op("sub", b, a), total),
    ]:
        cond = l.tmp(f"and i1 {cond}, {pred}")
    hot, rest = l.new("copychunk"), l.new("scalar")
    l.end(f"br i1 {cond}, label %{hot}, label %{rest}")
    l.label(hot)
    l.mem(
        "memcpy",
        l.tmp(f"inttoptr i64 {b} to ptr"),
        l.tmp(f"inttoptr i64 {a} to ptr"),
        total,
    )
    l.set(iv, op("add", i, count))
    l.set(length, op("add", size, count if read else total))
    l.label(rest)
    if read:
        l.label(skip)


def decode(f, b, after, names):
    """Recognize a complete LE gather of four bytes followed by Vec::push."""
    need(90 < len(b) < 210 and all(isinstance(s, str) for t, s in b))
    end = ends(b)
    i = 1

    def take(tag, pattern):
        nonlocal i
        need(i < len(b) and b[i][0] == tag)
        m = re.fullmatch(pattern, b[i][1])
        need(m)
        i += 1
        return m.groups()

    def exact(tag, s=""):
        take(tag, re.escape(s))

    def guard(test):
        nonlocal i
        j = end.get(i, -1)
        need(j > i and b[j - 1] == ("else", ""))
        exact("if", f"Copy({test})")
        i = j + 1

    c, iv, limit = take(
        "set", r"(\d+) Binary\(Lt, Usize, Copy\((\d+)\), Copy\((\d+)\)\)"
    )
    exact("if", f"Copy({c})")
    exact("else")
    exact("exit", "1")
    exact("done")
    (idx,) = take("set", rf"(\d+) Operand\(Copy\({iv}\)\)")
    exact("set", f"{iv} Binary(Add(Wrapping), Usize, Copy({iv}), Constant(Usize, 1))")
    (pair,) = take(
        "wide",
        rf"(\d+) (?:ProvenMul|OverflowingMul) 0 8 \[Copy\({idx}\), Constant\(Usize, 4\)\]",
    )
    (check,) = take("extract", rf"(\d+) 8 Copy\({pair}\)")
    guard(check)
    (first,) = take("extract", rf"(\d+) 0 Copy\({pair}\)")
    values = []
    index = first
    vec = None
    for k in range(4):
        (v,) = take("base", r"Copy\((\d+)\)")
        if not k:
            vec = v
        need(v == vec)
        exact("offset", "0")
        exact("offset", "0")
        (src,) = take("load", r"(\d+)")
        exact("base", f"Copy({vec})")
        exact("offset", "0")
        exact("offset", "16")
        (size,) = take("load", r"(\d+)")
        if k:
            (cond,) = take(
                "set",
                rf"(\d+) (?:Operand\(Constant\(Bool, 0\)\)|Binary\(Gt, Usize, Copy\({first}\), Constant\(Usize, {2**64 - 1 - k}\)\))",
            )
            guard(cond)
            (index,) = take(
                "set",
                rf"(\d+) Binary\(Add\(Strict\), Usize, Copy\({first}\), Constant\(Usize, {k}\)\)",
            )
        (cond,) = take(
            "set", rf"(\d+) Binary\(Ge, Usize, Copy\({index}\), Copy\({size}\)\)"
        )
        guard(cond)
        exact("base", f"Copy({src})")
        exact("index", f"1 Copy({index})")
        (byte,) = take("load", r"(\d+)")
        need(f["homes"][byte][0] == 1)
        values.append(byte)
    (arr,) = take("field", rf"(\d+) 0 Copy\({values[0]}\)")
    for k in range(1, 4):
        exact("field", f"{arr} {k} Copy({values[k]})")
    exact("block")
    (word,) = take(
        "set",
        rf"(\d+) Intrinsic\(Transmute\(Term\(\d+\), Int\(U32\)\), \[Copy\({arr}\)\]\)",
    )
    (ed,) = take("field", r"(\d+) 0 Constant\(Int\(U8\), 1\)")
    exact("field", f"{ed} 1 Constant(Int(U8), 0)")
    (tag,) = take(
        "set",
        rf"(\d+) Intrinsic\(Transmute\(Term\(\d+\), Int\(U16\)\), \[Copy\({ed}\)\]\)",
    )
    (nat,) = take(
        "set",
        rf"(\d+) Binary\(Eq, Int\(U16\), Copy\({tag}\), Constant\(Int\(U16\), 1\)\)",
    )
    exact("if", f"Copy({nat})")
    (le,) = take("set", rf"(\d+) Operand\(Copy\({word}\)\)")
    exact("exit", "0")
    exact("else")
    exact("done")
    take("call", rf"{le} 1_\d+_0 \[Copy\({arr}\)\]")
    exact("done")
    (value,) = take(
        "set",
        rf"(\d+) (?:BitCast\(Int\(U32\), Float\(Binary32\)|TruncatingCast\(Int\(U32\), Int\(I32\)), Copy\({le}\)\)",
    )
    cond, length, cap = take(
        "set", r"(\d+) Binary\(Eq, Usize, Copy\((\d+)\), Copy\((\d+)\)\)"
    )
    guard(cond)
    (dst,) = take("base", r"Copy\((\d+)\)")
    exact("index", f"4 Copy({length})")
    exact("store", f"Copy({value})")
    exact(
        "set",
        f"{length} Binary(Add(Strict), Usize, Copy({length}), Constant(Usize, 1))",
    )
    exact("done")
    need(i == len(b))
    ext = {iv, limit, vec, dst, cap, length}
    need(
        all(
            s.split()[0] not in ext
            for t, s in b
            if t in ("slot", "load", "field", "bulk", "addr", "call", "extract", "wide")
        )
    )
    need(len(ext) == 6 and all(f["homes"][v][0] == 8 for v in ext))
    need(f["homes"][value][0] == 4 and f["homes"][arr][0] == 4)
    defs = {
        s.split()[0]
        for t, s in b
        if t
        in ("set", "addr", "slot", "load", "extract", "wide", "field", "bulk", "call")
    }
    need(defs.isdisjoint({limit, vec}))
    need(not (defs - ext).intersection(re.findall(r"Copy\((\d+)\)", str(after))))
    return (iv, limit, vec, vec, dst, cap, length, 4)


def gather(funcs, names):
    count = 0
    for f in funcs.values():
        b = f["body"]
        match = ends(b)
        for i in reversed(range(len(b))):
            if b[i][0] != "loop":
                continue
            j = match[i]
            try:
                spec = decode(f, b[i : j + 1], b[j + 1 :], names)
            except (Skip, IndexError):
                continue
            b.insert(i + 1, ("gather", spec))
            count += 1
    return count
