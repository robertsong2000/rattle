# ARM64 Linux development

[中文指南](README.zh-CN.md) · [Frozen Orin results](records/orin-mir9/summary.md) · [Workloads](bench/projects)

The maintained branch is `arm64-native-opt7`. R78 and MIR-9 identify separate development series. All paths below are relative to the repository root. Build artifacts go under `build/arm64-linux/`.

## Quick checks

Use Linux x86-64 with Bash, Make, GNU patch, Python 3.12 and a virtual environment. The historical score replay needs only the Python standard library. The full checks also use pyelftools. Leave Python assertions enabled.

```sh
python3 -m venv build/venv
. build/venv/bin/activate
python3 -m pip install -r arm64-linux/requirements.txt
make -C arm64-linux check
```

## Build two host compilers

A compatible x86-64 bootstrap seed is required. In a separate checkout of [upstream revision 3237c149](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56), follow the [upstream bootstrap instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) to produce a complete Linux bootstrap build. Supply its **rattle/build** directory below. The seed helper extracts the compiler, AnTT, image, shim and import lists. The seed stays local. Do not use untrusted bootstrap binaries.

```sh
mkdir -p build
arm64-linux/seed.sh /path/to/upstream/rattle/build build/seed
export RATTLE_SEED="$PWD/build/seed"
docker build -t rattle-arm64-build:local - < arm64-linux/Dockerfile
export JOBS=4 THREADS=4
make -C arm64-linux native llvm
```

The Docker build wrapper uses the caller's UID and GID, a read-only repository mount and a separate output tree for each variant. Set `RATTLE_BUILD_IMAGE` to use an existing compatible local builder. Host compilation leaves the arm64_macos emitter crate at the bootstrap compiler's default optimization to avoid a known callee-save slot aliasing issue. Other host crates use the upstream O3 profile. The build checks the generated shims and imports against the seed. Both guest builds use whole-program O3 and disallow the original compiler's fallback backend.

## Compile one application

Each application uses a crate directory with a valid identifier and `src/main.rt` importing core and std. The CLI expects an unused output path. LLVM requires the Clang 18 driver on the host, with AArch64 support. Set `CLANG` to its absolute path if needed.

```sh
python3 arm64-linux/cross.py arm64-linux/bench/apps/mobile -o build/mobile-native
python3 arm64-linux/cross.py arm64-linux/bench/apps/mobile --backend llvm --save-temps -o build/mobile-llvm
```

The default native path uses [R78](../rattle/compiler/backend/arm64/src/emit.rt). The LLVM build copies that source to a temporary directory, installs [the MIR exporter](llvm/llvm.rt) and applies [its hook patch](llvm/export.patch) with no fuzz. The exporter uses a version-specific internal format. Update the hooks and [reader](llvm/mir.py) together when changing MIR.

The LLVM path lowers application functions, preserving the original Rattle runtime, standard library, entry code and ABI helpers. It replaces application bodies via a separate executable ELF segment. The linker rejects unsupported application MIR and relocations. This path targets little-endian Linux AArch64 static PIE using ARMv8.2-A, FP16 and dot product features. `--save-temps` retains MIR, IR, ABI assembly, optimization counts and function coverage. `--no-mir-opt` selects the original LLVM lowering. The LLVM optimizer still runs at O3.

## Four-way testing

Install QEMU user-mode AArch64, a static cross libc and an AArch64 GCC toolchain. The historical controls used GCC 11.4 and Clang 18.1. The default commands are `qemu-aarch64`, `aarch64-linux-gnu-gcc` and `clang-18`. Override them via `QEMU`, `CROSS_GCC` and `CLANG`. Set `AARCH64_SYSROOT` to the target directory containing `include/` for Clang. Optionally set `C_IMAGE` to a Docker image containing the GCC cross toolchain. `JOBS` controls parallel builds and `THREADS` applies per Rattle invocation.

```sh
make -C arm64-linux suite verify
export ORIN_HOST=orin
make -C arm64-linux orin SEED=1001
make -C arm64-linux orin SEED=1002
python3 arm64-linux/bench/report.py 1001 1002
```

The suite builds 141 Rattle projects for each backend and 140 C controls with each C compiler. The unsigned overflow probe has only Rattle implementations. The ELF audit checks 155 linked application functions. QEMU validates 159 timed inputs, 101 additional cases and 45 FP64 cases. Guard tests force the conservative paths for window, dot-product and copy optimizations. These are differential tests under `--unproved`, with no formal verdict.

Use a trusted SSH config alias with key authentication, known host keys, Python 3, Bash, GNU tar and a writable `/data` on a Jetson AGX Orin. Alternatively set `ORIN_COMMAND` to an existing SSH wrapper taking one command argument. Each run creates a new remote folder and retains it for inspection. Use a fresh positive run ID. Reports and raw timings are returned to `build/arm64-linux/suite/results/`. Each seed runs the applications 12 times and the algorithms 8 times per compiler on CPU 5 with balanced order. Combine only runs with identical inputs and executables.

## Datasets and interpretation

- The [public Orin run](records/orin-synthetic/summary.md) uses ID 78109. Recalculate it with `python3 arm64-linux/bench/report.py --synthetic`. The default public profile regenerates the original 30 algorithms and 100 variants. The 14 application workloads use generated inputs, including synthetic images, tensor values and PCM. GCC supplies differential references for synthetic applications. This checks backend agreement and does not independently validate each algorithm. The programs assume trusted fixed-format inputs.
- The [archived measurements](records/orin-mir9/summary.md) used different application inputs. The original photos, weight slices and audio are excluded. To validate an existing trusted copy with matching hashes, run `python3 arm64-linux/bench/prepare.py --archive /path/to/original/bench` after the suite build. The two profiles must be kept separate. Use `python3 arm64-linux/bench/report.py --historical` to recalculate the archived scores directly from the committed timings.
- Each score uses the median GCC time divided by the median tested time. Geometric means weight inputs within each application, then weight applications equally. Memory copy and comparison share one base algorithm. The 100 variants have ten equally weighted groups. Application timings include process startup and exit. The internal timer for the ten newer apps can include allocation. Algorithm timings use internal clocks.
- MobileNet uses small FP32 inputs, JPEG is grayscale baseline decoding and YOLO covers preprocessing and postprocessing. All results are single-core CPU measurements. The suite excludes rps and rz. The [round table](records/orin-mir9/rounds.csv) and [per-input times](records/orin-mir9/details.csv) include earlier experiments. The archived pair uses IDs 24091 and 24111. Regression examples include FP64 integration versus the first LLVM version and FIR variants versus native R78.
