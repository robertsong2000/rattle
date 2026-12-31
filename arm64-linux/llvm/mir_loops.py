"""Version unsigned counted loops with monotone checked subscripts.

Only speculate register-only non-trapping arithmetic. Test the last index
without touching memory, preserving the original checked loop on failure.
"""

import re
from mir import ops


class Skip(Exception):
    pass


def need(test):
    if not test:
        raise Skip()


def ends(body):
    stack = []
    out = {}
    for i, (tag, s) in enumerate(body):
        if tag in ("block", "if", "switch", "loop", "range_if"):
            stack.append(i)
        if tag == "done":
            out[stack.pop()] = i
    return out


def candidate(f, b, names, prefix):
    need(len(b) >= 15 and len(b) < 420)
    need(
        [t for t, s in b[:8]]
        == ["loop", "set", "if", "else", "exit", "done", "set", "set"]
    )
    need(b[4][1] == "1" and b[-1][0] == "done")
    test = re.fullmatch(
        r"(\d+) Binary\(Lt, Usize, Copy\((\d+)\), (Copy\(\d+\)|Constant\(Usize, \d+\))\)",
        b[1][1],
    )
    need(test and b[2][1] == "Copy(" + test[1] + ")")
    _, iv, limit = test.groups()
    fixed = not limit.startswith("Copy(")
    if fixed:
        need(2 <= int(limit.split(", ")[1][:-1]) <= 8)
        need(
            len(prefix) == 3
            and prefix[1] == ("set", f"{iv} Operand(Constant(Usize, 0))")
        )

    idx = b[6][1].split()[0]
    need(
        b[6][1] == f"{idx} Operand(Copy({iv}))"
        and b[7][1]
        == f"{iv} Binary(Add(Wrapping), Usize, Copy({iv}), Constant(Usize, 1))"
    )
    need(len({test[1], iv, idx}) == 3)
    # No implicit stores to locals or side effects in the speculative slice.
    need(
        all(
            t
            in (
                "set",
                "wide",
                "extract",
                "load",
                "base",
                "offset",
                "index",
                "if",
                "trap",
                "else",
                "done",
                "call",
                "field",
            )
            for t, s in b[8:]
        )
    )
    need(fixed or any("MaybeNan(" in s for t, s in b))
    defs = {
        s.split()[0]
        for t, s in b
        if t in ("field", "set", "wide", "extract", "load", "call")
    }
    need(
        not any(
            s.split()[0] in {iv, idx, test[1]}
            for t, s in b[8:]
            if t in ("field", "set", "wide", "extract", "load", "call")
        )
    )
    env = {}
    conds = {}
    checks = []
    fast = b[:8]
    bounds = 0

    def val(x):
        if x.startswith("Constant(Usize, "):
            return ("val", x)
        need(x.startswith("Copy("))
        i = x[5:-1]
        if i in env:
            return env[i]
        need(i not in defs and f["homes"][i][2] in ("Usize", "Int(U64)"))
        return ("val", x)

    env[idx] = ("last", val(limit))
    need(limit != "Copy(" + idx + ")")
    i = 8
    loads = []
    signed_tail = False
    while i < len(b) - 1:
        t, s = b[i]
        d, _, z = s.partition(" ")
        args = ops(s)
        if fixed and t == "load":
            loads.append(d)
        if (
            fixed
            and t == "wide"
            and len(loads) == 2
            and args == [f"Copy({v})" for v in loads]
        ):
            need(all(f["homes"][v][2] == "Int(I64)" for v in loads))
            need(bounds == 2 and sum(tag == "base" for tag, _ in b) == 2)
            fast.extend(checked_tail(f, b[i:-1], prefix, names))
            signed_tail = True
            break
        if t == "if":
            j = i + 1
            while b[j][0] == "field":
                j += 1
            need([a for a, _ in b[j : j + 4]] == ["call", "trap", "else", "done"])
            key = b[j][1].split()[1].split("_")
            need(len(key) == 3 and key[0] == "1")
            pred = conds.get(s)
            need(pred is not None)
            if pred[0] == "lt":
                need(names.get(key[1]) == "core::slice::out_of_bounds")
                bounds += 1
            else:
                need(names.get(key[1]) == "core::panicking::failed_operator_at")
            checks.append(pred)
            i = j + 4
            continue
        need(t in ("set", "wide", "extract", "load", "base", "index", "offset"))
        if t in ("set", "wide", "extract", "load"):
            # Only track single assignments, never reuse a stale expression.
            need(d not in env and "Copy(" + d + ")" not in conds)
            if (
                t == "wide"
                and z.startswith("OverflowingMul 0 8 ")
                and all(
                    x.startswith("Constant(Usize,")
                    or x.startswith("Copy(")
                    and f["homes"][x[5:-1]][2] in ("Usize", "Int(U64)")
                    for x in args
                )
            ):
                env[d] = ("pair", ("mul", val(args[0]), val(args[1])))
            if t == "extract":
                pair = val(args[0])
                need(pair[0] == "pair")
                if z.startswith("8 "):
                    conds["Copy(" + d + ")"] = pair[1]
                elif z.startswith("0 "):
                    env[d] = pair[1]
                else:
                    raise Skip()
            if t == "set":
                if z.startswith("Unary(Not, Usize,"):
                    env[d] = ("inv", val(args[0]))
                elif z.startswith("Binary(Gt, Usize,"):
                    rhs = val(args[1])
                    need(rhs[0] == "inv")
                    conds["Copy(" + d + ")"] = ("add", val(args[0]), rhs[1])
                elif z.startswith("Binary(Ge, Usize,"):
                    rhs = val(args[1])
                    need(rhs[0] == "val")
                    conds["Copy(" + d + ")"] = ("lt", val(args[0]), rhs)
                elif z.startswith("Binary(Add(Strict), Usize,"):
                    env[d] = ("add", val(args[0]), val(args[1]))
                elif "Intrinsic(" in z:
                    raise Skip()
        fast.append(b[i])
        i += 1
    need(bounds >= 1 and len(checks) >= 2)
    fast.append(b[-1])
    if fixed:
        need(signed_tail)
        product = b[-19][1].split()[0]
        need(
            sum(
                1
                for tag, arg in f["body"]
                if isinstance(arg, str) and ("Copy(" + product + ")") in arg
            )
            == 2
        )
        live = {iv, prefix[0][1].split()[0]}
        need(len(live) == 2)
        # A speculative bound flag may not replace a live result.
        need(
            sum(
                1
                for tag, args in f["body"]
                if isinstance(args, str)
                and ("Copy(" + b[-18][1].split()[0] + ")") in args
            )
            == 1
        )
        need(
            all(
                t != "set"
                or "Binary(" not in s
                or ", Usize," in s
                or ", Int(I64)," in s
                or ", Bool," in s
                for t, s in b
            )
        )
        seen = set()
        for t, s in b[1:]:
            for v in re.findall(r"Copy\((\d+)\)", s):
                need(v not in defs or v in seen or v in live)
            if t in ("field", "set", "wide", "extract", "load", "call"):
                seen.add(s.split()[0])
            if t == "set":
                need("Div(" not in s and "Rem(" not in s and "Intrinsic(" not in s)
        for j, (t, s) in enumerate(b):
            if t == "load":
                need(b[j - 1][0] == "index" and b[j - 2][0] == "base")
                need(b[j - 1][1].startswith("8 Copy("))
                need(b[j - 3][0] == "done" and b[j - 6][0] == "call")
                need(b[j - 6][1].split("[", 1)[1].startswith(b[j - 1][1][2:] + ","))

        # No observable writes in the loop. On an overflow replay in source
        # order with both live-in registers restored, for the exact panic.
        flag = str(len(f["homes"]))
        f["homes"][flag] = (1, True, "Bool")
        init = ("set", flag + " Operand(Constant(Bool, 0))")
        replay = [
            ("if", "Copy(" + flag + ")"),
            *prefix[:2],
            *b,
            ("else", ""),
            ("done", ""),
        ]
        fast = [init, ("block", ""), *fast, ("done", ""), *replay]

    return [("range_if", tuple(checks)), *fast, ("else", ""), *b, ("done", "")]


def version(funcs, names):
    n = 0
    for f in funcs.values():
        b = f["body"]
        match = ends(b)
        for i in reversed(range(len(b))):
            if b[i][0] != "loop" or not i or b[i - 1][0] != "block":
                continue
            j = match[i]
            if any(t in ("loop", "range_if") for t, s in b[i + 1 : j]):
                continue
            try:
                seq = candidate(f, b[i : j + 1], names, b[max(i - 3, 0) : i])
            except (Skip, IndexError):
                continue
            b[i : j + 1] = seq
            n += 1
    return n


def emit_range(l, checks):
    cache = {}
    safe = []

    def rec(expr):
        if expr in cache:
            return cache[expr]
        op = expr[0]
        if op == "val":
            a = l.val(expr[1], 64)
        elif op == "last":
            limit = rec(expr[1])
            a = l.tmp(f"sub i64 {limit}, 1")
        elif op in ("ugt", "ule", "uge"):
            left, right = rec(expr[1]), rec(expr[2])
            a = l.tmp(f"icmp {op} i64 {left}, {right}")
            safe.append(a)
        elif op == "sub":
            left, right = rec(expr[1]), rec(expr[2])
            a = l.tmp(f"sub i64 {left}, {right}")
        elif op == "lt":
            left, right = rec(expr[1]), rec(expr[2])
            a = l.tmp(f"icmp ult i64 {left}, {right}")
            safe.append(a)
        elif op in ("add", "mul"):
            left, right = rec(expr[1]), rec(expr[2])
            a, bad = l.overflow(op, left, right, 64, False)
            safe.append(l.tmp(f"xor i1 {bad}, true"))
        else:
            raise ValueError(expr)
        cache[expr] = a
        return a

    for exp in checks:
        rec(exp)
    q = "true"
    for x in safe:
        q = l.tmp(f"and i1 {q}, {x}")
    return l.tmp(f"freeze i1 {q}")


def checked_tail(f, tail, prefix, names):
    # A bounded dot product starting at zero. If both inputs to each
    # product have magnitude below 2**30, the sum of absolute values of
    # up to eight products is strictly below 2**63. Otherwise the normal
    # loop must execute to preserve the checked arithmetic and trap site.
    expected = "wide extract if call trap else done extract set set set set if call trap else done set"
    need([t for t, s in tail] == expected.split())
    flag = str(len(f["homes"]))
    seq = []
    for i in (2, 12):
        name = tail[i + 1][1].split()[1].split("_")
        need(
            name[0] == "1"
            and names.get(name[1]) == "core::panicking::failed_operator_at"
        )
        need(tail[i][1] == "Copy(" + tail[i - 1][1].split()[0] + ")")
    acc = tail[-1][1].split()[0]
    need(prefix[0] == ("set", acc + " Operand(Constant(Int(I64), 0))"))
    need(
        tail[8][1]
        .split(" ", 1)[1]
        .startswith("Binary(Add(Wrapping), Int(I64), Copy(" + acc + "),")
    )
    need(
        all(
            tag == "set" and ("Binary(" in arg or "Operand(" in arg)
            for tag, arg in tail[8:12] + tail[-1:]
        )
    )
    need(
        all(
            tag != "set" or "Div(" not in arg and "Rem(" not in arg for tag, arg in tail
        )
    )
    dest = tail[0][1].split()[0]

    def lhs(i):
        return tail[i][1].split()[0]

    need(tail[0][1].startswith(dest + " OverflowingMul 0 8 "))
    need(tail[1][1] == f"{lhs(1)} 8 Copy({dest})")
    need(tail[7][1] == f"{lhs(7)} 0 Copy({dest})")
    need(
        tail[8][1]
        == f"{lhs(8)} Binary(Add(Wrapping), Int(I64), Copy({acc}), Copy({lhs(7)}))"
    )
    need(tail[9][1] == f"{lhs(9)} Binary(Lt, Int(I64), Copy({lhs(8)}), Copy({acc}))")
    need(
        tail[10][1]
        == f"{lhs(10)} Binary(Lt, Int(I64), Copy({lhs(7)}), Constant(Int(I64), 0))"
    )
    need(tail[11][1] == f"{lhs(11)} Binary(Ne, Bool, Copy({lhs(9)}), Copy({lhs(10)}))")
    need(tail[-1][1] == f"{acc} Operand(Copy({lhs(8)}))")
    need(len({lhs(i) for i in [0, 1, 7, 8, 9, 10, 11, 17]}) == 8)
    for i, (tag, arg) in enumerate(tail):
        if i == 0:
            seq.append((tag, arg.replace("OverflowingMul", "BoundedMul")))
        elif i == 12:
            continue
        elif i == 2:
            seq.append(("set", f"{flag} Binary(BitOr, Bool, Copy({flag}), {arg})"))
        elif not (2 <= i <= 6 or 12 <= i <= 16):
            seq.append((tag, arg))
    return seq
