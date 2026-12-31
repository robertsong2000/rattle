"""Replay archived failures and vary the data without changing the input format."""

import subprocess as sp, sys, hashlib, struct, random, json, os, resource
from pathlib import Path

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
prefix = sys.argv[1:]
os.chdir(Path(__file__).parent)
sha = lambda b: hashlib.sha256(b).hexdigest()


def examples(k):
    b = Path("issues/data", k).read_bytes()
    yield "original", b
    if k == "integral":
        for j, (a, h) in enumerate(
            [
                (0.0, 2**-19),
                (-4.0, 2**-18),
                (3.2, -1.0e-5),
                (1e-308, 0.5),
                (1.0e200, 1e-12),
                (-0.0, 0.0),
                (1.0, 1e-200),
                (0.75, 1.0),
            ]
        ):
            yield str(j), b[:8] + struct.pack("<dd", a, h)
    else:
        for j in range(8):
            rng = random.Random(2018 + j)

            def element(i, k):
                if j == 0:
                    return float(i == k)
                if j == 1:
                    return 1.5 if i == k else (-0.375 if abs(i - k) == 1 else 0.0)
                return (rng.uniform(-1.0, 1.0) + (128 if i == k else 0.0)) * [
                    1.0,
                    0.5,
                    1e-100,
                    1e80,
                    1e-10,
                    1e-301,
                ][j - 2]

            yield (
                str(j),
                b[:8]
                + struct.pack(
                    "<16384d", *(element(i, k) for i in range(128) for k in range(128))
                ),
            )


def run(p, b):
    return sp.run([*prefix, str(p)], input=b, capture_output=True, timeout=12)


if __name__ == "__main__":
    report = {}
    for folder, k in [
        ("original", "integral"),
        ("original", "lu"),
        ("exact", "integral"),
        ("exact", "lu"),
        ("lu_diff", "lu"),
    ]:
        d = Path("issues", folder)
        for name, b in examples(k):
            result = {
                v: run(d / (k + "-" + v), b)
                for v in ["gcc", "clang", "llvm"] + ["opt78"]
            }
            ref = result["gcc"].stdout
            assert len(ref) == (8 if k == "integral" else 131072)
            if name == "original":
                assert ref == (d / (k + ".ref")).read_bytes()
            row = dict(input_sha=sha(b), expected=sha(ref), size=len(ref))
            for v, p in result.items():
                bad = (
                    None
                    if len(p.stdout) != len(ref)
                    else sum(
                        a != b
                        for a, b in zip(
                            struct.iter_unpack("8s", p.stdout),
                            struct.iter_unpack("8s", ref),
                        )
                    )
                )
                row[v] = dict(
                    status=p.returncode,
                    sha=sha(p.stdout),
                    bytes=len(p.stdout),
                    mismatches=bad,
                    ok=p.returncode == 0 and p.stdout == ref,
                )
                if p.returncode:
                    row[v]["error"] = p.stderr.decode(errors="replace")[:350]
            report[folder + "-" + k + "-" + name] = row
    print(json.dumps(report, indent=2))
    assert all(
        r[v]["ok"] for r in report.values() for v in ("gcc", "clang", "opt78", "llvm")
    )
