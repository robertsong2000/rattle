"""Run from stage on a Linux arm64 board. One run per seed."""

import os, sys, random, json, time, csv, platform, subprocess as sp
from pathlib import Path
from telemetry import now, sha, read_value, snap, activity, cores, cpu, require

root = Path(__file__).resolve().parent
os.chdir(root)
seed = int(sys.argv[1])
rng = random.Random(seed)
sp.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], check=True)
cases = json.loads(Path("cases.json").read_text()) + json.loads(
    Path("legacy.json").read_text()
)
require(
    len(cases) == 28 and len({r["app"] for r in cases}) == 14,
    "unexpected application set",
)
ccs = ["gcc", "clang", "opt78", sys.argv[2]]
reps = int(sys.argv[3])
require(reps % 4 == 0, "unbalanced")
dest = root / f"run-{seed}"
dest.mkdir()


def phase(word):
    (dest / "phase").write_text(word)
    print(now(), word, flush=True)


def run(r, v, verify=False):
    cmd = ["bin/" + r.get("program", r["app"]) + "-" + v] + r.get("cmd", {}).get(v, [])
    with open("data/" + r["key"], "rb") as f:
        begin = time.perf_counter_ns()
        p = sp.Popen(
            cmd, stdin=f, stdout=sp.PIPE if verify else sp.DEVNULL, stderr=sp.PIPE
        )
        out, err = p.communicate(timeout=60)
        ns = time.perf_counter_ns() - begin
    require(p.returncode == 0, (cmd, p.returncode, err[:200]))
    inner = 0 if r.get("legacy") else int(err.strip())
    require(0 <= inner < ns and (r.get("legacy") or inner > 0), (cmd, inner, ns))
    if verify:
        digest = sha(out)
        require(digest == r["expected"], (cmd, r["key"], digest))
        return dict(key=r["key"], cc=v, sha=digest, actual=sha(out), size=len(out))
    return ns, inner


board = dict(
    machine=platform.machine(),
    kernel=platform.release(),
    model=read_value("/proc/device-tree/model", "?").strip("\0"),
    cpu=cpu,
    governor=read_value(cores / "scaling_governor", "?"),
    maxkhz=read_value(cores / "scaling_max_freq", "?"),
    seed=seed,
    start=now(),
    manifest=sha(Path("SHA256SUMS").read_bytes()),
)
require(board["machine"] == "aarch64" and cpu in os.sched_getaffinity(0), board)
phase("idle")
mon = sp.Popen([sys.executable, "-B", str(root / "telemetry.py")], cwd=dest)
try:
    os.sched_setaffinity(0, {cpu})
    before = snap()
    time.sleep(3)
    board["idle_busy_pct"] = activity(before, snap())
    print(board, flush=True)
    require(board["idle_busy_pct"][0] < 15 and board["idle_busy_pct"][1] < 15, "busy")
    phase("verify")
    checks = []
    for r in cases:
        require(sha(Path("data", r["key"]).read_bytes()) == r["sha"], r["key"])
        for v in ccs:
            checks.append(run(r, v, True))
    (dest / "checks.json").write_text(json.dumps(checks, indent=1))
    phase("warmup")
    for r in cases:
        for v in ccs:
            run(r, v)
    with (dest / "times.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["round", "key", "cc", "position", "ns", "inner_ns", "khz"])
        for i in range(reps):
            phase(f"time-{i + 1}")
            if i % 4 == 0:
                orders = {r["key"]: rng.sample(ccs, 4) for r in cases}
            rng.shuffle(cases)
            for r in cases:
                order = orders[r["key"]]
                for j in range(4):
                    v = order[(i + j) % 4]
                    ns, inner = run(r, v)
                    w.writerow(
                        [
                            i + 1,
                            r["key"],
                            v,
                            j + 1,
                            ns,
                            inner,
                            read_value(cores / "scaling_cur_freq", "0"),
                        ]
                    )
            f.flush()
    board["end"] = now()
    (dest / "board.json").write_text(json.dumps(board, indent=2))
    phase("complete")
finally:
    (dest / "done").touch()
    require(mon.wait(timeout=5) == 0, "monitor")
