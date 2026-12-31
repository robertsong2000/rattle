"""Board-side runner. Parent and children pinned, each case counterbalanced."""

from pathlib import Path
import subprocess as sp, sys, time, csv, os, hashlib, json, platform, random, statistics, resource, zlib, shutil
from telemetry import activity, snap, now, sha, verify_fft, cpu, cores, read_value

suite, seed, rounds = sys.argv[1:]
seed = int(seed)
rounds = int(rounds)
assert rounds % 4 == 0 and platform.machine() == "aarch64"
versions = ["gcc", "clang", "opt78", "llvm"]
root = Path.cwd()
dest = root / (suite + "-" + str(seed))
dest.mkdir()
sp.run(["sha256sum", "--quiet", "-c", suite + ".sha"], check=True)
rows = json.loads(Path(suite + ".json").read_text())


def freq():
    return int(read_value(cores / "scaling_cur_freq", "0"))


def call(r, v, verify=False):
    binary = r["program"] + "-" + v
    args = (
        r["cmd"]["opt17" if v in ("opt78", "llvm") else v]
        if isinstance(r["cmd"], dict)
        else r["cmd"]
    )
    with open("data/" + r["file"], "rb") as f:
        t = time.perf_counter_ns()
        p = sp.Popen(
            ["bin/" + binary] + args,
            stdin=f,
            stdout=sp.PIPE if verify else sp.DEVNULL,
            stderr=sp.PIPE,
        )
        out, err = p.communicate(timeout=60)
        elapsed = time.perf_counter_ns() - t
    if p.returncode:
        raise ValueError((binary, r["key"], p.returncode, err[:256]))
    return elapsed if suite == "apps" else int(err), out


def phase(s):
    (dest / "phase").write_text(s)


def main():
    os.sched_setaffinity(0, {cpu})
    report = dict(
        start=now(),
        versions=versions,
        board=read_value("/proc/device-tree/model", "").strip("\0"),
        kernel=platform.release(),
        cpu=cpu,
        governor=read_value(cores / "scaling_governor", ""),
        seed=seed,
        rounds=rounds,
        checks={},
        idle=[],
    )
    assert "Orin" in report["board"]
    print(report, flush=True)
    phase("verify")
    for r in rows:
        entry = {}
        for v in versions:
            ns, out = call(r, v, True)
            assert ns > 0
            raw = zlib.decompress(out) if r["key"] == "pack" else out
            if r["key"] == "fft":
                verify_fft(raw)
            assert len(raw) == r["size"] and sha(raw) == r["reference"], (
                r["key"],
                v,
                len(raw),
                sha(raw),
            )
            entry[v] = dict(digest=sha(out), bytes=len(out))
        report["checks"][r["key"]] = entry
    print("Verified", len(rows), "x 4", flush=True)
    phase("idle")
    for i in range(10):
        a = snap()
        time.sleep(1.5)
        u = activity(a, snap())
        report["idle"].append(u)
        if u[0] < 5 and u[1] < 10:
            break
    phase("warmup")
    for r in rows:
        for v in versions:
            call(r, v)
    phase("timing")
    rng = random.Random(seed)
    with (dest / "times.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            ["round", "key", "compiler", "position", "ns", "start_khz", "end_khz"]
        )
        for i in range(rounds):
            rng.shuffle(rows)
            if i % 4 == 0:
                orders = {r["key"]: rng.sample(versions, 4) for r in rows}
            for r in rows:
                order = orders[r["key"]]
                j = i % 4
                for pos, v in enumerate(order[j:] + order[:j]):
                    f0 = freq()
                    dt, _ = call(r, v)
                    w.writerow([i + 1, r["key"], v, pos + 1, dt, f0, freq()])
            f.flush()
            print("Round", i + 1, now(), flush=True)
    phase("done")
    report["end"] = now()
    (dest / "board.json").write_text(json.dumps(report, indent=2))


phase("boot")
monitor = sp.Popen([sys.executable, str(root / "telemetry.py"), "monitor"], cwd=dest)
try:
    main()
finally:
    (dest / "done").touch()
    assert monitor.wait(timeout=5) == 0
