"""Monotone upper-bound analysis for nonnegative integer arithmetic.

Every assignment contributes to the union. Cyclic, address-taken and
unrecognized definitions retain their full type range. Track the snapshot
after a counted-loop test separately from the mutable induction variable.
"""

from collections import defaultdict
import re
from mir import ops

MAX = (1 << 64) - 1


def analyze(f):
    body = f["body"]
    homes = f["homes"]
    writers = defaultdict(list)
    unknown = {str(i) for i in range(f["params"])}
    for i, (t, s) in enumerate(body):
        if t == "local":
            unknown.update(re.findall(r"Copy\((\d+)\)", s))
        if t in (
            "set",
            "extract",
            "wide",
            "field",
            "load",
            "call",
            "tag",
            "variant",
            "addr",
            "symbol",
            "slot",
            "bulk",
            "tls",
            "lit",
        ):
            writers[s.split()[0]].append(i)
    bounds = {}
    snap = {}
    wide = {}
    for i, (t, s) in enumerate(body):
        if t != "loop" or i + 7 >= len(body) or body[i + 1][0] != "set":
            continue
        m = re.fullmatch(
            r"(\d+) Binary\(Lt, Usize, Copy\((\d+)\), (Copy\(\d+\)|Constant\(Usize, \d+\))\)",
            body[i + 1][1],
        )
        if not m or body[i + 1][0] != "set" or body[i + 2] != ("if", f"Copy({m[1]})"):
            continue
        j = i + 3
        if body[j : j + 3] == [("else", ""), ("exit", "1"), ("done", "")]:
            j += 3
        if (
            body[j][0] == "set"
            and body[j][1].endswith(f" Operand(Copy({m[2]}))")
            and m[1] != m[2]
        ):
            snap[j] = m[3]

    def top(k):
        return (1 << (homes[k][0] * 8)) - 1 if homes[k][0] in (1, 2, 4, 8) else MAX

    def val(x):
        if x.startswith("Copy("):
            k = x[5:-1]
            return bounds.get(k, (0, top(k)))
        n = int(x.rsplit(", ", 1)[1][:-1])
        return n, n

    def expr(i):
        t, s = body[i]
        d, _, z = s.partition(" ")
        args = ops(z)
        if i in snap:
            return 0, max(0, val(snap[i])[1] - 1)
        if t == "extract":
            k = args[0][5:-1]
            if k in wide and z.startswith("0 "):
                return wide[k]
            return
        if t != "set" or not args:
            return
        a, b = val(args[0])
        if z.startswith("Operand("):
            return a, b
        if z.startswith("TruncatingCast(") and re.match(
            r"TruncatingCast\((Int\(U\d+\)|Usize),", z
        ):
            return a, b
        if z.startswith("Unary(Not, Usize,"):
            return MAX - b, MAX - a
        if not z.startswith("Binary(") or len(args) != 2:
            return
        name, ty = z[7:].split(", ")[:2]
        c, e = val(args[1])
        if ty not in ["Usize", "Int(U64)", "Int(I32)", "Int(U32)"]:
            return
        signed = ty == "Int(I32)"
        if min(a, c) < 0 or (signed and max(b, e) >= 1 << 31):
            return
        if name.startswith("Add("):
            return a + c, b + e
        if name.startswith("Sub(") and a >= e:
            return a - e, b - c
        if name.startswith("Sub(Strict)") and not signed and i >= 6:
            # Recognize the explicit underflow trap immediately before sub.
            pred = body[i - 6]
            if pred[0] != "set":
                return
            id = pred[1].split(" ")[0]
            if (
                pred == ("set", f"{id} Binary(Lt, {ty}, {args[0]}, {args[1]})")
                and body[i - 5] == ("if", "Copy(" + id + ")")
                and [t for t, _ in body[i - 4 : i]] == ["call", "trap", "else", "done"]
                and "Copy(" + id + ")" not in args
            ):
                return 0, max(0, b - c)
        if name.startswith("Div(Strict)"):
            return 0, b // max(1, c)
        if name.startswith("Rem(Strict)"):
            return 0, min(b, max(0, e - 1))
        if name == "BitAnd":
            return 0, min(b, e)
        if (
            name == "Gt"
            and b <= c
            or name == "Ge"
            and b < c
            or name == "Lt"
            and a >= e
            or name == "Le"
            and a > e
        ):
            return 0, 0

    for _ in range(6):
        prev = len(bounds) + len(wide)
        for k, idxs in writers.items():
            if k in unknown or k in bounds or k in wide:
                continue
            t, s = body[idxs[0]]
            if t == "wide" and len(idxs) == 1:
                args = ops(s)
                if not re.match(r"\d+ OverflowingMul 0 (4|8) ", s) or len(args) != 2:
                    continue
                ty = (
                    homes[args[0][5:-1]][2]
                    if args[0].startswith("Copy(")
                    else args[0].split("(", 1)[1].split(",")[0]
                )
                if ty not in ("Usize", "Int(U64)", "Int(I32)", "Int(U32)"):
                    continue
                cap = {
                    "Usize": MAX,
                    "Int(U64)": MAX,
                    "Int(I32)": 2**31 - 1,
                    "Int(U32)": 2**32 - 1,
                }[ty]
                a, b = val(args[0])
                c, e = val(args[1])
                if 0 <= a <= b <= cap and 0 <= c <= e <= cap and b * e <= cap:
                    wide[k] = (a * c, b * e)
                continue
            if homes[k][0] not in (1, 2, 4, 8):
                continue
            vs = [expr(i) for i in idxs]
            if all(v is not None and 0 <= v[0] <= v[1] <= top(k) for v in vs):
                lo = min(v[0] for v in vs)
                hi = max(v[1] for v in vs)
                if (lo, hi) != (0, top(k)):
                    bounds[k] = (lo, hi)
        if len(bounds) + len(wide) == prev:
            break
    n = 0
    for i, (t, s) in enumerate(body):
        if t not in ("wide", "set"):
            continue
        k = s.split(" ", 1)[0]
        if t == "wide" and k in wide:
            body[i] = (t, s.replace("OverflowingMul", "ProvenMul"))
            n += 1
        if (
            t == "set"
            and bounds.get(k) == (0, 0)
            and re.match(r"\d+ Binary\((Ge|Gt|Le|Lt),", s)
        ):
            body[i] = ("set", k + " Operand(Constant(Bool, 0))")
            n += 1
    return n
