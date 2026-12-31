"""Board-side runner. Separate correctness, warmup, and paired timing."""

import csv, datetime, hashlib, json, math, os, platform, random, re, struct, subprocess as sp, sys, time, zlib
from pathlib import Path
from statistics import mean


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def read_value(path, default):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


cpu = int(os.environ.get("BENCH_CPU", "5"))
cores = Path("/sys/devices/system/cpu/cpu%d/cpufreq" % cpu)


def snap():
    lines = Path("/proc/stat").read_text().splitlines()
    idle = {}
    for line in lines:
        k, *v = line.split()
        if re.fullmatch("cpu[0-9]+", k):
            t = list(map(int, v[:8]))
            idle[k] = (sum(t), t[3] + t[4])
    return idle


def activity(prev, cur):
    rates = {}
    for k, (total, idle) in cur.items():
        if k not in prev:
            continue
        t, i = prev[k]
        rates[k] = 100 * (1 - (idle - i) / max(total - t, 1))
    value = rates.pop("cpu%d" % cpu)
    return round(value, 2), round(mean(rates.values()), 2)


def state():
    mem = (
        int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
        // 1024
    )
    return [
        now(),
        os.getloadavg()[0],
        int(read_value(cores / "scaling_cur_freq", "0")),
        mem,
    ]


def monitor():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0) - {cpu})})
    with open("load.csv", "w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "time",
                "load1",
                "cpu_khz",
                "available_mib",
                "cpu_busy",
                "other_mean_busy",
                "phase",
            ]
        )
        prev = snap()
        while not Path("done").exists():
            phase = Path("phase").read_text()
            time.sleep(1)
            cur = snap()
            w.writerow(state() + list(activity(prev, cur)) + [phase])
            prev = cur
            f.flush()


def phase(name):
    Path("phase").write_text(name)


def verify_fft(result):
    ref = Path("data/fft.ref").read_bytes()
    require(len(result) == len(ref), "FFT length")
    worst = 0
    for (x, y), (a, b) in zip(
        struct.iter_unpack("<ff", result), struct.iter_unpack("<ff", ref)
    ):
        err = math.hypot(x - a, y - b)
        require(
            err <= 0.0005 + 0.00001 * math.hypot(a, b), ("FFT tolerance", err, a, b)
        )
        worst = max(worst, err)
    return worst


if __name__ == "__main__":
    monitor()
