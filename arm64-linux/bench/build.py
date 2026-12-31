"""Rebuild both Rattle backends and their C controls from the same checkout."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "llvm")]
from cross import BUILD, compile_crates
from link import build
from audit import audit

jobs = int(os.environ.get("JOBS", "4"))
projects = (HERE / "projects").read_text().splitlines()
out = BUILD / "suite"


def dest(rel):
    p = Path(rel)
    if rel.startswith("apps/"):
        return (
            Path("bench/extra" if p.name == "uintcheck" else "bench/stage/bin") / p.name
        )
    if rel.startswith("fp/"):
        return Path("bench/diag/issues") / p.parent.name / p.name
    return Path("bench/v2/bin") / ("main" if p.name == "measure" else p.name)


def rattle():
    for variant in ["native", "llvm"]:
        # Diagnostics embed source paths. Match both the CLI and the frozen build.
        for group in ["apps", "core", "fp"]:
            subset = [k.split("/", 1)[1] for k in projects if k.startswith(group + "/")]
            compile_crates(
                variant,
                HERE / group,
                out / "work" / group,
                subset,
                jobs,
                "cases" if group == "fp" else "projects",
            )

    def link_project(rel):
        p = Path("work") / rel
        build(rel)
        for f, label in [("native", "opt78"), ("llvm", "llvm")]:
            shutil.copy2(p / f, str(dest(rel)) + "-" + label)
        return dict(
            json.loads((p / "coverage.json").read_text()),
            sha256=hashlib.sha256((p / "llvm").read_bytes()).hexdigest(),
        )

    with ThreadPoolExecutor(jobs) as pool:
        stats = dict(zip(projects, pool.map(link_project, projects)))
    Path("results/coverage.json").write_text(json.dumps(stats, indent=2))
    audit()


def controls():
    flags = [
        "-std=c11",
        "-O3",
        "-march=armv8.2-a+fp16+dotprod",
        "-ffp-contract=off",
        "-fno-fast-math",
    ]
    sysroot = Path(
        os.environ.get("AARCH64_SYSROOT", "/usr/aarch64-linux-gnu")
    ).resolve()
    clang = [
        os.environ.get("CLANG", "clang-18"),
        "--target=aarch64-linux-gnu",
        "--sysroot=" + str(sysroot),
        "-isystem",
        str(sysroot / "include"),
    ]
    gcc = os.environ.get("CROSS_GCC", "aarch64-linux-gnu-gcc")
    files = []
    for rel in projects:
        if rel == "apps/uintcheck":
            continue
        src = rel + "/src/main.c"
        target = str(dest(rel))
        files.append((src, target))

    def obj(pair):
        src, target = pair
        sp.run(clang + flags + ["-c", str(HERE / src), "-o", target + ".o"], check=True)

    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(obj, files))

    # One container per worker amortizes Docker startup across the suite.
    def gcc_batch(batch):
        wrapper = []
        if os.getenv("C_IMAGE"):
            wrapper = [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--user",
                f"{os.getuid()}:{os.getgid()}",
                "-v",
                f"{out}:/out",
                "-v",
                f"{HERE}:/inputs:ro",
                "-w",
                "/out",
                os.environ["C_IMAGE"],
            ]
        inputs = "/inputs" if wrapper else str(HERE)
        script = """set -eu
        while [ "$#" -gt 0 ];do
            "$CC" $FLAGS "$1" -static -lm -o "$2-gcc"
            "$CC" "$2.o" -static -lm -o "$2-clang"
            shift 2
        done"""
        args = [arg for src, target in batch for arg in (inputs + "/" + src, target)]
        sp.run(
            wrapper
            + [
                "env",
                "CC=" + gcc,
                "FLAGS=" + " ".join(flags),
                "bash",
                "-c",
                script,
                "build",
                *args,
            ],
            check=True,
        )

    with ThreadPoolExecutor(jobs) as pool:
        list(
            pool.map(gcc_batch, [files[i::jobs] for i in range(min(jobs, len(files)))])
        )
    for _, target in files:
        Path(target + ".o").unlink()


if __name__ == "__main__":
    out.mkdir(exist_ok=True, parents=True)
    os.chdir(out)
    Path("results").mkdir(exist_ok=True)
    assert len(set(projects)) == 141
    for rel in projects:
        dest(rel).parent.mkdir(parents=True, exist_ok=True)
    for action in sys.argv[1:] or ["rattle", "controls"]:
        {"rattle": rattle, "controls": controls}[action]()
