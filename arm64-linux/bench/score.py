import csv, statistics as st, json, sys, hashlib, collections
from pathlib import Path


def score(v, seeds, save=True):
    cc = (
        ["gcc", "clang", "opt78", "llvm"]
        if v == "primary"
        else ["opt78", "control", "llvm", "scalar"]
        if v == "control"
        else ["llvm", "cold", "bounds", "both"]
    )
    d = Path("results/stage")
    base = Path("bench/stage")
    cases = {
        r["key"]: r
        for f in ["cases", "legacy"]
        for r in json.load(open(base / (f + ".json")))
    }
    data = []
    boards = []
    for seed in seeds:
        p = d / ("run-" + seed)
        b = json.load(open(p / "board.json"))
        assert (
            b["manifest"]
            == hashlib.sha256(
                (
                    (Path("work/diagnostic") if v == "diag" else base) / "SHA256SUMS"
                ).read_bytes()
            ).hexdigest()
        )
        ver = json.load(open(p / "checks.json"))
        assert {
            (r["key"], r["cc"])
            for r in ver
            if r["actual"] == cases[r["key"]]["expected"]
        } == {(k, c) for k in cases for c in cc}
        ts = list(csv.DictReader(open(p / "times.csv")))
        n = len(ts) // 112
        assert (
            n >= 4
            and n % 4 == 0
            and collections.Counter((r["key"], r["cc"], int(r["position"])) for r in ts)
            == {(k, c, i): n // 4 for k in cases for c in cc for i in range(1, 5)}
        )
        assert len({(r["key"], r["cc"], r["round"]) for r in ts}) == n * 112
        loads = [
            float(r["other_mean_busy"])
            for r in csv.DictReader(open(p / "load.csv"))
            if r["phase"].startswith("time-")
        ]
        boards.append(
            dict(
                b,
                busy=st.mean(loads),
                rounds=n,
                checks=len(ver),
                measurements=len(ts),
                khz=st.median(int(r["khz"]) for r in ts),
            )
        )
        data.extend(ts)
    res = {"boards": boards, "versions": cc}
    for m in ["ns", "inner_ns"]:
        subset = {k: r for k, r in cases.items() if m == "ns" or not r.get("legacy")}
        ms = {
            k: [
                st.median(int(r[m]) for r in data if r["key"] == k and r["cc"] == c)
                / 1e6
                for c in cc
            ]
            for k in subset
        }
        apps = list(dict.fromkeys(r["app"] for r in subset.values()))

        def avg(rates):
            return [st.geometric_mean(col) for col in zip(*rates)]

        by = {
            a: avg(
                [
                    [row[0] / t for t in row]
                    for k, row in ms.items()
                    if subset[k]["app"] == a
                ]
            )
            for a in apps
        }
        summary = {
            key: avg([by[a] for a in group])
            for key, group in [("new", apps[:10]), ("all", apps), ("old", apps[10:])]
            if group
        }
        res[m] = dict(ms=ms, by=by, summary=summary)
        if save:
            for k, t in {**by, **summary}.items():
                print(
                    m, k, " ".join(f"{a:.1%}" for a in t[1:]), f"{t[-1] / t[-2]:.2f}x"
                )
    if save:
        (d / ("score-" + "-".join(seeds) + ".json")).write_text(
            json.dumps(res, indent=2)
        )
    return res


if __name__ == "__main__":
    score(sys.argv[1], sys.argv[2:])
