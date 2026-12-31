"""Local transformations over the typed MIR exported by Rattle."""

from mir_copy import batch, gather
from mir_windows import windows
from mir_ranges import analyze
from mir_loops import version

import collections
import re


def sink_positions(f, names):
    """Delay building a private, non-escaping source position until failure.

    Cross only a pure comparison and its direct conditional branch.
    Do not move the check or arguments that can fail or access memory.
    """
    b = f["body"]
    refs = collections.Counter(re.findall(r"Copy\((\d+)\)", str(b)))
    moved = 0
    for i in range(len(b) - 5):
        if b[i][0] != "field":
            continue
        tags, args = zip(*b[i : i + 6])
        if tags != ("field", "field", "set", "if", "call", "trap"):
            continue
        first = re.fullmatch(r"(\d+) 0 Copy\((\d+)\)", args[0])
        if not first:
            continue
        obj, file = first.groups()
        if refs[obj] != 1 or not re.fullmatch(
            obj + r" 8 Constant\(Int\(U64\), \d+\)", args[1]
        ):
            continue
        if (
            int(obj) < f["params"]
            or f["homes"][obj][0] != 16
            or f["homes"][file][0] != 8
        ):
            continue
        cond, op = args[2].split(" ", 1)
        if (
            cond in (file, obj)
            or not op.startswith("Binary(Ge,")
            or args[3] != f"Copy({cond})"
        ):
            continue
        key = args[4].split()[1].split("_")
        if (
            len(key) != 3
            or key[0] != "1"
            or key[2] != "0"
            or names.get(key[1]) != "core::slice::out_of_bounds"
        ):
            continue
        if not args[4].endswith("Copy(" + obj + ")]"):
            continue
        b[i : i + 4] = b[i + 2 : i + 4] + b[i : i + 2]
        moved += 1
    return moved


def optimize(funcs, names):
    return dict(
        positions=sum(sink_positions(f, names) for f in funcs.values()),
        versioned=version(funcs, names),
        windows=windows(funcs, names),
        batched=batch(funcs, names),
        ranged=sum(analyze(f) for f in funcs.values()),
        gathered=gather(funcs, names),
    )
