"""Prepare and validate the board bundle. No SSH and no third-party input downloads."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess as sp
import sys
from concurrent.futures import ThreadPoolExecutor
from generate import applications, core, extra

here = Path(__file__).resolve().parent
suite = here.parents[1] / "build/arm64-linux/suite"
out = suite / "bench"
qemu = os.environ.get("QEMU", "qemu-aarch64")
versions = ["gcc", "clang", "opt78", "llvm"]


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def read(path):
    return json.loads(path.read_text())


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def run(path, blob, err=None):
    r = sp.run([qemu, path], input=blob, capture_output=True, timeout=90)
    if err:
        if not r.returncode or r.stdout or err.encode() not in r.stderr:
            raise ValueError((path, err, r.stderr[:200]))
    elif r.returncode or not r.stdout:
        raise ValueError((path, r.returncode, r.stderr[:200]))
    return r.stdout


def validate(job):
    base, filename, ref, err, ccs = job
    blob = filename.read_bytes()
    for cc in ccs:
        result = run(str(base) + "-" + cc, blob, err)
        if not err and sha(result) != ref:
            raise ValueError((filename, cc, sha(result), ref))


def manifest(base, name):
    files = [
        p
        for p in sorted(base.rglob("*"))
        if p.is_file() and p.name != name and "__pycache__" not in p.parts
    ]
    (base / name).write_text(
        "".join(
            sha(p.read_bytes()) + "  " + str(p.relative_to(base)) + "\n" for p in files
        )
    )


def main(archive):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    stage = out / "stage"
    v2 = out / "v2"
    diag = out / "diag/issues"
    for name in ["stage", "v2", "extra", "diag"]:
        for f in (here / name).glob("*.py"):
            shutil.copyfile(f, out / name / f.name)
    shutil.copyfile(here / "v2/core.json", v2 / "core.json")
    core.generate(v2 / "data", diag / "data")
    for key, h in read(here / "diag/reference.json").items():
        path = diag / key
        if key.endswith(".ref"):
            path.write_bytes(
                run(
                    path.with_name(path.stem + "-gcc"),
                    (diag / "data" / path.stem).read_bytes(),
                )
            )
        if sha(path.read_bytes()) != h:
            raise ValueError(key)
    tasks = []
    for r in read(v2 / "core.json"):
        tasks.append(
            (
                v2 / "bin" / r["program"],
                v2 / "data" / r["file"],
                r["reference"],
                None,
                versions,
            )
        )
    (stage / "data").mkdir(exist_ok=True)
    if not archive:
        for name, blob in applications.generate():
            (stage / "data" / name).write_bytes(blob)
    for file in ["cases.json", "legacy.json"]:
        rows = read(here / "stage" / file)
        for r in rows:
            path = stage / "data" / r["key"]
            base = stage / "bin" / r["app"]
            if archive:
                shutil.copyfile(archive / "stage/data" / path.name, path)
                if sha(path.read_bytes()) != r["sha"]:
                    raise ValueError(path)
            else:
                blob = path.read_bytes()
                ref = run(str(base) + "-gcc", blob)
                r.update(
                    sha=sha(blob),
                    size=len(blob),
                    expected=sha(ref),
                    reference=sha(ref),
                    detail="Generated input " + r["key"],
                    out=len(ref),
                    check="GCC differential",
                    more=None,
                )
            tasks.append((base, path, r["expected"], None, versions))
        dump(stage / file, rows)
    items = []
    for old, (app, blob, err) in zip(
        read(here / "extra/cases.json"), extra.generate(stage), strict=True
    ):
        assert app == old["app"] and (err or None) == old["err"]
        path = out / "extra" / old["file"]
        base = (out / "extra" if app == "uintcheck" else stage / "bin") / app
        if archive:
            blob = (archive / "extra" / path.name).read_bytes()
            if sha(blob) != old["sha"]:
                raise ValueError(path)
        elif not err:
            old["ref"] = sha(
                extra.ref if app == "uintcheck" else run(str(base) + "-gcc", blob)
            )
        old["sha"] = sha(blob)
        path.write_bytes(blob)
        items.append(old)
        tasks.append(
            (
                base,
                path,
                old["ref"],
                err,
                versions[2:] if err or app == "uintcheck" else versions,
            )
        )
    dump(out / "extra/cases.json", items)
    assert len(tasks) == 260 and len(items) == 101
    with ThreadPoolExecutor(int(os.getenv("JOBS", "4"))) as pool:
        list(pool.map(validate, tasks))
    fp = sp.check_output([sys.executable, out / "diag/check.py", qemu])
    assert len(json.loads(fp)) == 45
    (suite / "results/qemu-fp.json").write_bytes(fp)
    print("PASS: 159 timed inputs, 101 extra cases, 45 FP64 cases")
    manifest(stage, "SHA256SUMS")
    manifest(v2, "core.sha")
    (out / "dataset").write_text(("archived" if archive else "synthetic") + "\n")
    manifest(out, "checks.sha")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, help="trusted historical bench directory")
    if not __debug__:
        raise SystemExit("Python assertions must be enabled")
    (out / "checks.sha").unlink(missing_ok=True)
    main(p.parse_args().archive)
