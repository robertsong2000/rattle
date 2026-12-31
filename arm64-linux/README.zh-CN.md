# Rattle ARM64 Linux 维护指南

这是从 [xymoxy/rattle](https://github.com/xymoxy/rattle) 延续的独立维护分支，项目源自 [Anthropic Rattle](https://github.com/anthropics/rattle)。沿用分支名 `arm64-native-opt7`，目前包含原生后端 R78、LLVM 后端 MIR-9 和四方评测体系。完整参数见[英文指南](README.md)。

## 选择后端

| 路径 | 主要实现 | 用途 |
|---|---|---|
| [原生 R78](../rattle/compiler/backend/arm64/src) | 从 MIR 直接生成 ARM64 机器码，包含寄存器复用、浮点优化、循环优化与 NEON 指令生成 | 默认编译路径 |
| [LLVM MIR-9](llvm) | 导出具体类型和布局，执行区间分析、检查下沉、循环快慢路径与批量读写，再交给 LLVM 18 | 应用函数优化与交叉对照 |
| [评测工具](bench) | 成对的 Rattle 与 C 源码、输入生成器、QEMU 校验、Orin 测试和计分 | 回归检查与基线对比 |

LLVM 构建只在临时副本安装导出器，保留原生启动代码、标准库和辅助函数。测试使用 `--unproved`，ARM64 机器码没有端到端形式化证明。请仅处理可信源码和固定格式的测试输入。

## 构建

在 Linux x86-64 主机的仓库根目录操作。需要 Docker、Bash、Make、GNU patch、Python 3.12 和 Clang 18。先在独立目录按[原版引导说明](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)完成 3237c149 的引导编译。已有完整引导目录时直接复用，下面第一条脚本的输入是原版的 `rattle/build`。该目录必须含引导编译器、AnTT、链接镜像及接口文件。

```bash
python3 -m venv build/venv
source build/venv/bin/activate
python3 -m pip install -r arm64-linux/requirements.txt
make -C arm64-linux check
arm64-linux/seed.sh /path/to/upstream/rattle/build build/seed
export RATTLE_SEED="$PWD/build/seed"
docker build -t rattle-arm64-build:local - < arm64-linux/Dockerfile
export JOBS=4 THREADS=4
make -C arm64-linux native llvm
python3 arm64-linux/cross.py arm64-linux/bench/apps/mobile -o build/mobile-native
python3 arm64-linux/cross.py arm64-linux/bench/apps/mobile --backend llvm --save-temps -o build/mobile-llvm
```

首次运行使用空闲输出路径。指定 `--save-temps` 可以查看 MIR、LLVM IR、优化计数和符号覆盖清单。指定 `--backend llvm --no-mir-opt` 可以对照初版 LLVM 代码生成路径。默认生成文件位于 `build/arm64-linux/`，不进入版本库。

## 校验与上板

安装 AArch64 GCC 交叉工具链、静态 libc 及 QEMU。可用 `QEMU`、`CLANG`、`CROSS_GCC` 和 `AARCH64_SYSROOT` 指定路径。若已有带交叉 GCC 的镜像，设置 `C_IMAGE`。评测时使用已核验主机密钥的 SSH 别名，板端需要 Python 3、GNU tar 和可写的 `/data`。运行编号请使用未占用的正整数。

```bash
make -C arm64-linux suite verify
export ORIN_HOST=orin
make -C arm64-linux orin SEED=1001
make -C arm64-linux orin SEED=1002
python3 arm64-linux/bench/report.py 1001 1002
```

也可用 `ORIN_COMMAND` 指定接收一个远程命令参数的本地 SSH 包装脚本。每次在板上新建目录，结果回传到 `build/arm64-linux/suite/results/`。同一输入、同一二进制的多场计时可以合并。应用按进程端到端计时，新增十项另计内部耗时。基础算法和变体使用内部计时。各输入取中位数，按 GCC 耗时除以待测耗时，再按应用或分组取等权几何平均。数值越高越快。

## 数据与维护边界

- [公开输入实测](records/orin-synthetic/summary.md)编号为 78109，运行 `python3 arm64-linux/bench/report.py --synthetic` 可以复算。公开版可再生 30 项基础算法、100 个变体的原始输入。14 个应用默认使用合成输入，按 GCC 的结果做差分校验。固定测试程序不适合读取任意文件。未纳入 rps 或 rz。
- [MIR-9 历史成绩](records/orin-mir9/summary.md)来自两场 Orin 实测。原始应用输入中的照片、音频和模型权重切片未公开。无需这些数据即可执行 `python3 arm64-linux/bench/report.py --historical` 从原始计时复算。持有受信任本地数据副本时，可在编译评测程序后执行 `python3 arm64-linux/bench/prepare.py --archive /path/to/bench` 恢复历史输入并核对哈希。
- 单核 CPU 工作负载覆盖小规模 MobileNet、灰度 JPEG 及 YOLO 前后处理等。不能据此推断完整模型或 GPU、NPU 性能。原生版和 LLVM 版各有优势，应同时观察 [分组成绩](records/orin-mir9/rounds.csv) 和 [逐输入耗时](records/orin-mir9/details.csv)。
