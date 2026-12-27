# ARM64 code generation regression test

This probe checks aligned and unaligned little-endian loads, unsigned
comparisons, shifts, overlapping stores, nonconsecutive byte pairs,
32-lane SIMD masks, overlapping moves, byte fills and mismatch counts.
The Python reference uses deterministic inputs and checks every output byte.

From the repository root, run these commands with a compiler built from
this checkout. Set `RATTLE` to its absolute path if it lives elsewhere.

```sh
cd rattle
test_dir=bootstrap/macos/tests/arm64_codegen
mkdir -p ../build
"${RATTLE:-../build/rattle}" build --unproved --target aarch64-linux \
    -O3 --whole-program --no-fallback --threads "${THREADS:-4}" \
    --crate-name probe --output ../build/probe \
    --library-crates core,os,access,heap,global,alloc,std \
    core=library/core/src/lib.rt \
    os=library/os/src/lib.rt,core \
    global=library/global/src/lib.rt,core \
    access=library/access/src/lib.rt,core,os \
    alloc=library/alloc/src/lib.rt,core,global \
    heap=library/heap/src/lib.rt,core,os,access,alloc \
    std=library/std/src/lib.rt,core,os,access,heap,global,alloc \
    "probe=$test_dir/src/main.rt,core,os,std"
python3 "$test_dir/check.py" ../build/probe
```

Run the last command on ARM64 Linux with Python 3.9 or later. On an x86
Linux host, pass `qemu-aarch64` before the probe path. The expected count
is 77,908 byte windows, 77,579 mask pairs, 115 copies, 1,035 move cases and
460 byte difference counts. Rebuild the probe when the input format changes.

The memory probe times the loop to exercise register lifetimes across
calls. The checker ignores timing and compares only stdout. To confirm
that the mismatch loop vectorized, look for CMEQ, ADDV and SMOV in the
generated ARM64 code. These differential tests provide no formal proof.
