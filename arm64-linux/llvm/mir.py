"""Reader for the version-locked, monomorphized Rattle MIR interchange."""

from pathlib import Path
import re, collections


def read(path):
    names = {}
    syms = {}
    lens = {}
    funcs = {}
    f = None
    for line in (path / "module.mir").read_text().splitlines():
        if not line.startswith("@"):
            continue
        tag, _, arg = line[1:].partition(" ")
        if tag == "name":
            i, name = arg.split(" ", 1)
            names[i] = name
        elif tag == "sym":
            k, x = arg.split()
            syms[k] = int(x)
        elif tag == "len":
            i, x = arg.split()
            lens[i] = int(x)
        elif tag == "F":
            i, n, size, word, frame = arg.split()
            if names.get(i, "").startswith(path.name + "::"):
                f = funcs[i] = dict(
                    id=i,
                    name=names[i],
                    params=int(n),
                    frame=int(frame),
                    size=int(size),
                    word=word == "true",
                    homes={},
                    body=[],
                )
        elif tag == "end":
            f = None
        elif f is not None:
            if tag == "H":
                n, w, t = arg.split(" ", 2)
                f["homes"][str(len(f["homes"]))] = (int(n), w == "true", t)
            else:
                f["body"].append((tag, arg))
    if not funcs or not syms or not lens:
        raise ValueError(("incomplete MIR", path, names.get("0")))
    return funcs, names, syms, lens


opre = re.compile(r"Copy\(\d+\)|(?:Wide)?Constant\([\w()]+, \d+\)")


def ops(s):
    return opre.findall(s)


if __name__ == "__main__":
    out = collections.Counter()
    ex = {}
    names = collections.Counter()
    bad = []
    sizes = collections.Counter()
    for rel in Path("projects").read_text().splitlines():
        path = Path("work") / rel
        if not (path / "runtime").is_file():
            continue
        try:
            fs, _, _, _ = read(path)
        except Exception as e:
            bad.append(e)
            continue
        for f in fs.values():
            names[path.name] += 1
            for tag, s in f["body"]:
                k = tag
                if tag == "set":
                    k = s.split(" ", 1)[1].replace("Intrinsic(", "").split("(")[0]
                if k == "Binary" or k == "Unary":
                    k += "." + s.split("(", 1)[1].split(",")[0]
                out[k] += 1
                ex[k] = s
                if tag == "call":
                    sizes[len(ops(s))] += 1
    print("funcs", sum(names.values()), "projects", len(names), "bad", bad[:3], sizes)
    for k in sorted(out):
        print(k, out[k], ex[k][:90])
