#!/usr/bin/env bash
# Run in a new, private directory containing the prepared bench/ tree on Orin.
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
ulimit -c 0
seed=${1:?supply a fresh positive integer run ID}
[[ $seed =~ ^[1-9][0-9]*$ ]]
test ! -e "results/stage/run-$seed"
test ! -e "results/v2/core-$seed"
mkdir -p results/{stage,v2}
(
    cd bench
    sha256sum --quiet -c checks.sha
    python3 diag/check.py >"../results/fp-$seed.json"
    python3 extra/board_extra.py >"../results/extra-$seed.json"
    (cd stage && python3 run.py "$seed" llvm 12)
    mv "stage/run-$seed" ../results/stage/
    (cd v2 && python3 runner.py core "$seed" 8)
    mv "v2/core-$seed" ../results/v2/
)
cp bench/dataset results/
cp bench/checks.sha results/
