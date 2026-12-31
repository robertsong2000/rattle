from pathlib import Path
import csv, json, statistics as st, collections, sys


def score(seeds):
    p = Path("bench/v2")
    cases = json.load(open(p / "core.json"))
    cc = ["gcc", "clang", "opt78", "llvm"]
    rows = []
    boards = []
    for seed in seeds:
        q = Path("results/v2/core-" + seed)
        board = json.load(open(q / "board.json"))
        assert board["versions"] == cc
        checks = board.pop("checks")
        assert all(
            all(checks[x["key"]][c]["digest"] == x["reference"] for c in cc)
            for x in cases
        )
        rs = list(csv.DictReader(open(q / "times.csv")))
        assert all(int(r["ns"]) > 0 for r in rs)
        assert collections.Counter(
            (r["key"], r["compiler"], int(r["position"])) for r in rs
        ) == {(x["key"], c, i): 2 for x in cases for c in cc for i in range(1, 5)}
        assert len(set((r["key"], r["compiler"], r["round"]) for r in rs)) == len(rs)
        loads = [
            float(r["other_mean_busy"])
            for r in csv.DictReader(open(q / "load.csv"))
            if r["phase"] == "timing"
        ]
        boards.append(
            dict(
                board,
                busy=st.mean(loads),
                khz=st.median(int(r["start_khz"]) for r in rs),
            )
        )
        rows += rs

    def avg(arr):
        return [st.geometric_mean(a) for a in zip(*arr)]

    res = {
        "versions": cc,
        "boards": boards,
        "detail": {},
        "summary": {},
        "families": {},
    }
    for cat in ["base", "variant"]:
        by = collections.defaultdict(list)
        for x in cases:
            if x["cat"] != cat:
                continue
            k = x["key"]
            ms = [
                st.median(
                    int(r["ns"]) for r in rows if r["key"] == k and r["compiler"] == c
                )
                / 1e6
                for c in cc
            ]
            by[x["group"]].append([ms[0] / a for a in ms])
            res["detail"][k] = dict(cat=cat, label=x["label"], group=x["group"], ms=ms)
        res["families"][cat] = {k: avg(t) for k, t in by.items()}
        res["summary"][cat] = avg(res["families"][cat].values())
        print(cat, len(by), sum(map(len, by.values())), res["summary"][cat])
    return res


if __name__ == "__main__":
    Path("results/core.json").write_text(
        json.dumps(score(sys.argv[1:]), ensure_ascii=False, indent=2)
    )
