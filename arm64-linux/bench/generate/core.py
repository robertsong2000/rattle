"""Reproduce the original trusted numeric inputs in a disposable directory."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import hashlib

here = Path(__file__).resolve().parent


def generate(dest, diag):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        src = work / "src"
        src.mkdir()
        for filename in ["main.c", "main.rt"]:
            shutil.copyfile(here.parent / "core/measure/src" / filename, src / filename)
        shutil.copyfile(here / "legacy.json", src / "legacy.json")
        data = work / "stage/data"
        data.mkdir(parents=True)
        for script in ["fixtures", "variants", "more"]:
            subprocess.run(
                [sys.executable, here / (script + ".py"), "stage/data"],
                cwd=work,
                check=True,
            )
        dest.mkdir(parents=True, exist_ok=True)
        diag.mkdir(parents=True, exist_ok=True)
        for x in json.loads((here.parent / "v2/core.json").read_text()):
            p = data / x["file"]
            if hashlib.sha256(p.read_bytes()).hexdigest() != x["sha"]:
                raise ValueError("Unexpected input hash for " + p.name)
            shutil.copyfile(p, dest / p.name)
        shutil.copyfile(data / "fft.ref", dest / "fft.ref")
        shutil.copyfile(data / "lu64", diag / "lu")
        shutil.copyfile(data / "integral", diag / "integral")


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(sys.argv[2]))
