"""Validate and pool balanced runs, then write a portable Markdown report."""

import argparse
import json
import os
from pathlib import Path
import score
import v2score

here = Path(__file__).resolve().parent


def report(ids):
    if (
        not __debug__
        or len(set(ids)) != len(ids)
        or not all(x.isdecimal() for x in ids)
    ):
        raise SystemExit("Use distinct numeric seeds with assertions enabled")
    app = score.score("primary", ids, save=False)
    core = v2score.score(ids)
    dataset = Path("bench/dataset").read_text().strip()
    assert dataset in ("synthetic", "archived")
    boards = app["boards"] + core["boards"]
    assert len({(x["cpu"], x["kernel"], x["governor"]) for x in boards}) == 1
    labels = {
        x["app"]: x["title"]
        for f in ("cases", "legacy")
        for x in json.load(open("bench/stage/" + f + ".json"))
    }
    rows = [
        ("New apps (10)", app["ns"]["summary"]["new"]),
        ("New apps, internal timer", app["inner_ns"]["summary"]["new"]),
        ("Original apps (4)", app["ns"]["summary"]["old"]),
        ("All apps (14)", app["ns"]["summary"]["all"]),
        ("Base algorithms (30)", core["summary"]["base"]),
        ("Code variants (100)", core["summary"]["variant"]),
    ]
    rows.extend((labels[k], v) for k, v in app["ns"]["by"].items())
    board = boards[0]
    lines = [
        f"# ARM64 Linux · {dataset} inputs",
        "",
        f"{board['model']} · CPU {board['cpu']} · {board['kernel']} · {board['governor']}",
        "",
        f"Run IDs {', '.join(ids)}. Ratios use per-input medians and equal-weight geometric means. Higher is faster.",
        "",
        "| Workload | GCC | Clang | Native | LLVM |",
        "|---|---:|---:|---:|---:|",
    ]
    for k, v in rows:
        lines.append("| " + k + " | " + " | ".join(f"{val:.2%}" for val in v) + " |")
    return "\n".join(lines) + "\n", dict(
        dataset=dataset, applications=app, algorithms=core
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    frozen = parser.add_mutually_exclusive_group()
    frozen.add_argument("--historical", action="store_true")
    frozen.add_argument(
        "--synthetic",
        action="store_true",
        help="recalculate the published synthetic run",
    )
    parser.add_argument("ids", nargs="*")
    opts = parser.parse_args()
    if opts.historical or opts.synthetic:
        if opts.ids:
            parser.error("record replay uses fixed run IDs")
        os.chdir(
            here.parent
            / "records"
            / ("orin-mir9" if opts.historical else "orin-synthetic")
        )
        text, metrics = report(["24091", "24111"] if opts.historical else ["78109"])
        assert text == Path("summary.md").read_text()
    else:
        if not opts.ids:
            parser.error("supply at least one run ID")
        os.chdir(here.parents[1] / "build/arm64-linux/suite")
        text, metrics = report(opts.ids)
        stem = Path("results") / ("report-" + "-".join(opts.ids))
        stem.with_suffix(".json").write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2) + "\n"
        )
        stem.with_suffix(".md").write_text(text)
    print(text)
