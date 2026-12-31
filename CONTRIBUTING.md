# Contributing to Rattle for ARM64 Linux

Target `arm64-native-opt7` for this independent fork. Keep native emission, LLVM lowering and benchmark changes in separate commits where practical. Preserve the Apache 2.0 license and upstream notices.

1. Read [the repository instructions](AGENTS.md) and the [Linux build guide](arm64-linux/README.md). Use a clean output directory when switching compiler revisions.
2. Run `make -C arm64-linux check`. For code generation changes, rebuild the relevant compiler, run the four-way differential suite and add a regression covering the changed path. A fast path also needs an exercised fallback.
3. Include commands, compiler versions, CPU, run IDs, input profile and regressions in the change description. Keep reference algorithms, validation and timing boundaries consistent. Preserve overflow behavior and floating-point evaluation order.
4. Keep hostnames, credentials, private input data, binary artifacts and build directories out of commits. Document any redistributable test data and its license.
5. State which checks passed and which platforms remain untested. These Linux ARM64 builds do not provide a machine-code proof. For changes to the shared emitter, consider the inherited Apple Silicon and Android paths as well.

## Inherited port guidance

The following contribution and CI notes describe [the xymoxy port](https://github.com/xymoxy/rattle), including its macOS release flow. They apply when sending changes to that project.

Anthropic's [`anthropics/rattle`](https://github.com/anthropics/rattle) is a research preview and does not take contributions. This fork does, for the ARM64 port: macOS on Apple Silicon, ARM64 Linux and Android. It is not affiliated with Anthropic.

## Before you start

- For a large change, open an issue first, so we can agree on the approach before you spend time on it.
- Get a compiler from the [latest release](https://github.com/xymoxy/rattle/releases) and follow the [macOS quickstart](rattle/bootstrap/macos/README.md). Building from source takes hours; you rarely need to.
- Read [`skills/rattle/SKILL.md`](skills/rattle/SKILL.md) before writing `.rt` code, contracts or proofs, and [`skills/antt/SKILL.md`](skills/antt/SKILL.md) before writing `.antt`. Neither language is Rust, Lean or Agda.

## What a pull request needs

1. **One topic per pull request.** Small, separate commits are easier to review than one large one.
2. **Say how you tested it.** Name the commands you ran and on which machine.
3. **Run the checks that apply:**

   | You changed | Run |
   |---|---|
   | Anything under `rattle/` | `./rattle/bootstrap/macos/rattle-macos self-test` and `python3 -B rattle/bootstrap/macos/check_native.py build/rattle` |
   | The compiler | `python3 -B rattle/bootstrap/macos/rebuild_local.py`: the last two builds must match byte for byte |
   | ARM64 Linux output | `rattle/bootstrap/macos/tests/build_linux_tests.sh`, then `run_linux_tests.sh` on an ARM64 Linux machine |
   | `rattle/library/` or `rattle/compiler/backend/runtime/` | Say whether you ran their proofs. We run them before merging. |

   CI builds the compiler on macOS and runs the ARM64 Linux programs on every pull request.
4. **Add a test** for new behavior, next to the others in [`rattle/bootstrap/macos/tests/`](rattle/bootstrap/macos/tests/).

## Proved and tested are different

The ARM64 backend is not formally verified. AnTT proofs cover a program down to its MIR; the ARM64 machine code that the compiler emits is tested, not proved. Please keep that line clear in code comments, docs and pull request descriptions:

- Say "proved" only for what AnTT checks.
- A new system call that upstream's proofs do not cover goes in an `unproved` module, as [`library/std/src/os/linux/unproved.rt`](rattle/library/std/src/os/linux/unproved.rt) does.

## How we review

- We test every pull request on macOS and on ARM64 Linux before merging. Sometimes we also test on an Android phone.
- If we find a small, clear mistake, we fix it ourselves in a separate commit on top. Your commits keep your name.
- We ask you only about design questions, and we collect them into one message.

## License

Contributions are accepted under the [Apache License 2.0](LICENSE), the license of the rest of the repository.
