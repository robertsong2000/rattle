"""Offline differential and guard tests for the compiler in the parent directory."""

from pathlib import Path
import sys, subprocess as sp, json, hashlib, re, shutil, tempfile

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
import os

suite = root.parents[1] / "build" / "arm64-linux" / "suite"
from link import Module, link, asm
from mir_opt import sink_positions
from mir_ranges import analyze
from mir_loops import ends


def unit():
    names = {"3": "core::slice::out_of_bounds"}
    b = [
        ("field", "1 0 Copy(0)"),
        ("field", "1 8 Constant(Int(U64), 4)"),
        ("set", "2 Binary(Ge, Usize, Copy(9), Copy(8))"),
        ("if", "Copy(2)"),
        ("call", "4 1_3_0 [Copy(9), Copy(8), Copy(1)]"),
        ("trap", ""),
    ]
    f = dict(
        params=0,
        homes={"0": (8, True, "Int(U64)"), "1": (16, False, "Usize")},
        body=b[:],
    )
    assert sink_positions(f, names) == 1 and f["body"][2:4] == b[:2]
    for bad in [
        b + [("local", "Copy(1)")],
        b[:2]
        + [("set", "0 Binary(Ge, Usize, Copy(9), Copy(8))"), ("if", "Copy(0)")]
        + b[4:],
    ]:
        assert not sink_positions(dict(f, body=bad), names)
    assert not sink_positions(dict(f, body=b), {"3": "other"})
    for x, y, proof in [
        (0, 2**64 - 1, 1),
        (1, 2**64 - 1, 1),
        (2, 2**63, 0),
        (65536, 65536, 1),
    ]:
        f = {
            "params": 0,
            "homes": {"0": (16, False, "Usize")},
            "body": [
                (
                    "wide",
                    f"0 OverflowingMul 0 8 [Constant(Usize, {x}), Constant(Usize, {y})]",
                )
            ],
        }
        assert analyze(f) == proof
    for v in [-(2**63), -(2**30), -(2**30) + 1, -1, 0, 2**30 - 1, 2**30, 2**63 - 1]:
        assert (((v + 1073741823) % (2**64)) > 2147483646) == (abs(v) >= 2**30)
    print("position escape, clobber, callee, unsigned overflow, signed limits: pass")


def integration(a, mode):
    p = Path("work/apps") / a
    m = Module(p)
    if mode == "fallback":
        import mir_loops

        original = mir_loops.emit_range
        mir_loops.emit_range = lambda l, checks: "false"
        try:
            code = m.emit()
        finally:
            mir_loops.emit_range = original
        assert m.stats["versioned"] + m.stats["windows"]
    elif mode == "replay":
        # Make every nontrivial sample conservatively trigger replay.
        code = m.emit()
        code, n = re.subn(
            r"icmp ugt i64 (%\w+), 2147483646", r"icmp uge i64 \1, 0", code
        )
        assert n == 4
    elif mode == "scalar":
        assert m.stats["batched"] or m.stats["gathered"]
        for f in m.fs.values():
            f["body"] = [r for r in f["body"] if r[0] not in ("batch", "gather")]
        code = m.emit()
    with tempfile.TemporaryDirectory(dir=".") as name:
        q = Path(name)
        shutil.copy2(p / "runtime", q / "runtime")
        (q / "code.ll").write_text(code)
        (q / "abi.s").write_text(asm(m))
        for n in ["code.ll", "abi.s"]:
            sp.run(
                [root / "cc", "-c", q / n, "-o", q / (n.split(".")[0] + ".o")],
                check=True,
            )
        link(q, m)
        n = 0
        for x in json.load(open("bench/stage/cases.json")):
            if x["app"] != a:
                continue
            r = sp.run(
                [os.environ.get("QEMU", "qemu-aarch64"), q / "llvm"],
                input=(Path("bench/stage/data") / x["key"]).read_bytes(),
                capture_output=True,
                timeout=60,
            )
            assert (
                r.returncode == 0
                and hashlib.sha256(r.stdout).hexdigest() == x["expected"]
            ), (x["key"], r.stderr[:100])
            n += 1
        print(a, mode, n, "passed", flush=True)


if __name__ == "__main__":
    unit()
    if "--unit" in sys.argv:
        sys.exit(0)
    os.chdir(suite)
    for a, t in [
        ("jpeg", "fallback"),
        ("jpeg", "replay"),
        ("mobile", "fallback"),
        ("yolo", "scalar"),
        ("cloud", "scalar"),
        ("mobile", "scalar"),
    ]:
        integration(a, t)
