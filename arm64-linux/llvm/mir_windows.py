"""Version small rectangular read-only loop nests, including edge padding."""

from mir_loops import ends, Skip, need
from mir import ops
import re


def lit(n):
    return ("val", f"Constant(Usize, {n})")


def analyze(f, b, names):
    # The outer loop takes the body in its true arm, the inner uses an
    # early continue to the outer loop. The fallback retains every edge.
    need(
        len(b) < 450
        and b[-4:] == [("else", ""), ("exit", "1"), ("done", ""), ("done", "")]
    )
    need([t for t, s in b].count("loop") == 2 and b[0][0] == "loop")
    need(
        all(
            t
            in (
                "loop",
                "set",
                "if",
                "exit",
                "else",
                "done",
                "field",
                "base",
                "index",
                "load",
                "wide",
                "extract",
                "call",
                "trap",
            )
            for t, s in b
        )
    )
    need(any("MaybeNan(" in s for t, s in b))
    env = {}
    conds = {}
    checks = []
    fast = []
    loadguards = 0
    dims = 0
    i = 0
    defs = [
        s.split()[0]
        for t, s in b
        if t in ("set", "field", "wide", "extract", "load", "call")
    ]

    def val(x):
        if x.startswith("Constant(Usize, "):
            return ("val", x)
        need(x.startswith("Copy("))
        k = x[5:-1]
        if k in env:
            return env[k]
        need(k not in defs and f["homes"][k][2] in ("Int(U64)", "Usize"))
        return ("val", x)

    def endpoint(x, high=True):
        if x[0] == "iv":
            return lit(x[1] - 1 if high else 0)
        if x[0] == "val":
            return x
        need(x[0] in ("add", "mul", "sub"))
        return (x[0], endpoint(x[1], high), endpoint(x[2], high))

    while i < len(b) - 4:
        t, s = b[i]
        d, _, z = s.partition(" ")
        args = ops(z)
        if t == "loop":
            m = re.fullmatch(
                r"(\d+) Binary\(Lt, Usize, Copy\((\d+)\), Constant\(Usize, (\d+)\)\)",
                b[i + 1][1],
            )
            need(
                m
                and b[i + 1][0] == "set"
                and b[i + 2] == ("if", f"Copy({m[1]})")
                and 2 <= int(m[3]) <= 8
            )
            j = i + 3
            if dims:
                need(b[j : j + 3] == [("else", ""), ("exit", "1"), ("done", "")])
                need(b[i - 1] == ("set", f"{m[2]} Operand(Constant(Usize, 0))"))
                j += 3
            need(b[j][0] == "set" and b[j][1].endswith(f" Operand(Copy({m[2]}))"))
            snap = b[j][1].split()[0]
            need(defs.count(snap) == 1 and defs.count(m[2]) == 1 + dims)
            need(
                b[j + 1]
                == (
                    "set",
                    f"{m[2]} Binary(Add(Wrapping), Usize, Copy({m[2]}), Constant(Usize, 1))",
                )
            )
            env[snap] = ("iv", int(m[3]))
            dims += 1
            fast.extend(b[i : j + 2])
            i = j + 2
            continue
        if t == "if":
            pred = conds.get(s)
            need(pred is not None)
            if b[i + 1 : i + 4] == [("else", ""), ("exit", "0"), ("done", "")]:
                need(pred[0] in ("ugt", "ule"))
                checks.append(pred)
                i += 4
                continue
            j = i + 1
            while b[j][0] == "field":
                j += 1
            need([u for u, _ in b[j : j + 4]] == ["call", "trap", "else", "done"])
            key = b[j][1].split()[1].split("_")
            need(key[0] == "1" and pred[0] in ("lt", "add", "mul", "uge"))
            if pred[0] == "lt":
                need(names.get(key[1]) == "core::slice::out_of_bounds")
                loadguards += 1
            else:
                need(names.get(key[1]) == "core::panicking::failed_operator_at")
            checks.append(pred)
            i = j + 4
            continue
        if t == "set" and z.startswith("Binary(") and ", Usize," in z:
            x, y = map(val, args)
            op = z[7:].split(",")[0]
            need(defs.count(d) == 1)
            if op == "Gt" and y[0] == "inv":
                conds[f"Copy({d})"] = ("add", endpoint(x), endpoint(y[1]))
            elif op == "Ge":
                conds[f"Copy({d})"] = ("lt", endpoint(x), endpoint(y, False))
            elif op in ("Gt", "Lt"):
                conds[f"Copy({d})"] = (
                    "ugt" if op == "Gt" else "uge",
                    endpoint(x, False),
                    endpoint(y),
                )
            elif op == "Le":
                conds[f"Copy({d})"] = ("ule", endpoint(x), endpoint(y, False))
            elif op == "Add(Strict)":
                env[d] = ("add", x, y)
                checks.append(endpoint(env[d]))
            elif op == "Sub(Strict)":
                need(y[0] == "val")
                checks.append(("uge", endpoint(x, False), endpoint(y)))
                env[d] = ("sub", x, y)
            else:
                raise Skip()
        elif t == "set" and z.startswith("Unary(Not, Usize,"):
            need(defs.count(d) == 1)
            env[d] = ("inv", val(args[0]))
        elif t == "wide":
            need(defs.count(d) == 1 and z.startswith("OverflowingMul 0 8 "))
            env[d] = ("pair", ("mul", *map(val, args)))
        elif t == "extract":
            need(defs.count(d) == 1)
            pair = val(args[0])
            need(pair[0] == "pair")
            if z.startswith("8 "):
                conds[f"Copy({d})"] = endpoint(pair[1])
            elif z.startswith("0 "):
                env[d] = pair[1]
            else:
                raise Skip()
        elif t == "set":
            need("Intrinsic(" not in z)
        else:
            need(t in ("index", "load", "base", "done"))
        fast.append((t, s))
        i += 1
    need(loadguards >= 2 and dims == 2)
    return [("range_if", tuple(checks)), *fast, *b[-4:], ("else", ""), *b, ("done", "")]


def windows(funcs, names):
    n = 0
    for f in funcs.values():
        b = f["body"]
        match = ends(b)
        for i in reversed(range(2, len(b))):
            if b[i][0] != "loop" or b[i - 1][0] != "block":
                continue
            j = match[i]
            if any(t == "range_if" for t, s in b[i:j]):
                continue
            try:
                seq = analyze(f, b[i : j + 1], names)
            except (Skip, IndexError):
                continue
            b[i : j + 1] = seq
            n += 1
    return n
