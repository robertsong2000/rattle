import hashlib, json, sys, resource, subprocess as sp, os
from pathlib import Path

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {int(os.environ.get("BENCH_CPU", "5"))})
assert "Orin" in Path("/proc/device-tree/model").read_text()
res = []
for x in json.load(open("extra/cases.json")):
    b = Path("extra", x["file"]).read_bytes()
    assert hashlib.sha256(b).hexdigest() == x["sha"]
    row = {}
    err = x["err"]
    app = x["app"]
    for cc in ([] if err or app == "uintcheck" else ["gcc", "clang"]) + [
        "opt78",
        "llvm",
    ]:
        path = Path("extra" if app == "uintcheck" else "stage/bin", app + "-" + cc)
        r = sp.run([path], input=b, capture_output=True, timeout=20)
        if err:
            assert r.returncode != 0 and not r.stdout and err.encode() in r.stderr, (
                x,
                r.stderr[:200],
            )
            row[cc] = [r.returncode, r.stderr.decode()]
        else:
            assert r.returncode == 0, (x, r.stderr[:200])
            row[cc] = hashlib.sha256(r.stdout).hexdigest()
            assert row[cc] == x["ref"], (x, cc)
    assert row["opt78"] == row["llvm"]
    res.append(dict(app=app, file=x["file"], values=row))
print(json.dumps(res, indent=2))
