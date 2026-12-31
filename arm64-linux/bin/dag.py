"""Schedule steps.sh compilation units by dependency. Run inside the build container."""

import sys, subprocess as sp, concurrent.futures as cf, graphlib, os
from pathlib import Path

compiler, stage = sys.argv[1:]


def name(c):
    return c.split("/")[-1].split(":")[-1]


deps = {}
for row in sys.stdin:
    c, root, *req = row.split()
    deps[c] = root, req


def parents(c):
    seen = {}

    def visit(x):
        if x in seen:
            return
        for dep in deps[x][1]:
            visit(dep)
        seen[x] = True

    visit(c)
    return list(seen)[:-1]


def target(c, s):
    return f"{stage}/{name(c)}.{s}"


graph = graphlib.TopologicalSorter()
for c, (root, req) in deps.items():
    for action in ["interface", "codegen-interface", "bodies"]:
        graph.add(
            (c, action),
            *((d, a) for d in req for a in ["interface", "codegen-interface"]),
        )
    graph.add((c, "object"), *((d, "bodies") for d in parents(c) + [c]))


def work(c, action):
    root, req = deps[c]
    cmd = [
        compiler,
        action,
        "--library-crates",
        "core,os,access,heap,global,alloc,std",
        "--crate-name",
        name(c),
        "--output",
        target(c, action),
    ]
    if action == "object":
        # A host O3 build of this emitter aliases the three callee-save slots.
        # The guest applications still use whole-program O3.
        if name(c) != "arm64_macos":
            cmd += ["-O3", "--profile", "compiler/cli/rattle/profile.txt"]
        cmd += [target(c, "bodies")] + [target(d, "bodies") for d in parents(c)]
    else:
        for d in req:
            for flag in ["interface", "codegen-interface"]:
                cmd += ["--" + flag, target(d, flag)]
        cmd.append(root)
    r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT)
    if r.returncode:
        print(c, action, r.stdout.decode(errors="replace"), flush=True)
        r.check_returncode()
    print(name(c), action, flush=True)


graph.prepare()
pending = {}
with cf.ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS", "4"))) as pool:
    while graph.is_active():
        for job in graph.get_ready():
            pending[pool.submit(work, *job)] = job
        for f in cf.wait(pending, return_when=cf.FIRST_COMPLETED).done:
            f.result()
            graph.done(pending.pop(f))
