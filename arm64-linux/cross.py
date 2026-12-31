"""Build trusted Rust-dialect crates on an x86-64 Docker host."""

import argparse
import concurrent.futures
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / "build/arm64-linux"


def compile_crates(variant, inputs, output, projects, jobs=1, mount="projects"):
    """Each invocation gets its own Docker process and distinct outputs."""
    compiler = BUILD / variant
    if not (compiler / "rattle").is_file():
        raise SystemExit(f"run arm64-linux/build.sh {variant} first")
    if jobs < 1:
        raise ValueError("jobs must be positive")
    output.mkdir(parents=True, exist_ok=True)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--init",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/tmp",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "-e",
        "THREADS=" + os.getenv("THREADS", "4"),
        "-e",
        "OUTPUT=" + ("runtime" if variant == "llvm" else "native"),
        "-v",
        f"{ROOT}:/src:ro",
        "-v",
        f"{compiler}:/src/rattle/build:ro",
        "-v",
        f"{inputs}:/{mount}:ro",
        "-e",
        "INPUTS=/" + mount,
        "-v",
        f"{output}:/out",
        "-w",
        "/src/rattle",
        os.getenv("RATTLE_BUILD_IMAGE", "rattle-arm64-build:local"),
        "bash",
        "/src/arm64-linux/bin/cross-build",
    ]

    def run(batch):
        subprocess.run(cmd + batch, check=True)

    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        list(
            pool.map(run, [projects[i::jobs] for i in range(min(len(projects), jobs))])
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project", type=Path)
    ap.add_argument("-o", "--output", required=True, type=Path)
    ap.add_argument("--backend", choices=["native", "llvm"], default="native")
    ap.add_argument(
        "--no-mir-opt", action="store_true", help="use original LLVM lowering"
    )
    ap.add_argument("--save-temps", action="store_true")
    ap.add_argument(
        "--version", action="version", version="Rattle ARM64 Linux / R78 + LLVM MIR-9"
    )
    args = ap.parse_args()
    p = args.project.resolve()
    if (
        not re.fullmatch("[A-Za-z_][A-Za-z0-9_]*", p.name)
        or not (p / "src/main.rt").is_file()
    ):
        ap.error("expected a crate identifier and src/main.rt")
    if args.no_mir_opt and args.backend != "llvm":
        ap.error("--no-mir-opt requires --backend llvm")
    target = args.output.absolute()
    saved = Path(str(target) + ".build")
    if target.exists() or (args.save_temps and saved.exists()):
        ap.error("output already exists")
    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        work = Path(folder)
        compile_crates(args.backend, p.parent, work, [p.name])
        path = work / p.name
        if args.backend == "llvm":
            sys.path.insert(0, str(HERE / "llvm"))
            from link import build

            build(path, optimize_mir=not args.no_mir_opt)
        target.parent.mkdir(parents=True, exist_ok=True)
        if args.save_temps:
            shutil.copytree(path, saved)
        shutil.copy2(path / args.backend, target)


if __name__ == "__main__":
    main()
