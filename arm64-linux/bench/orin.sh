#!/usr/bin/env bash
# Use an SSH config host alias, or a local command that accepts one remote command.
set -euo pipefail
cd "$(dirname "$0")"
seed=${1:?supply a fresh positive integer run ID}
[[ $seed =~ ^[1-9][0-9]*$ ]]
remote() {
    if [[ -n ${ORIN_COMMAND:-} ]]; then "$ORIN_COMMAND" "$1"
    else ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes "${ORIN_HOST:?set an SSH alias}" "$1"; fi
}
suite=../../build/arm64-linux/suite
cp board.sh "$suite/"
(
    cd "$suite"
    test ! -e "results/stage/run-$seed"
    test ! -e "results/v2/core-$seed"
    (cd bench && sha256sum --quiet -c checks.sha)
    dest=$(remote 'mktemp -d /data/rattle-bench.XXXXXXXX')
    [[ $dest =~ ^/data/rattle-bench\.[a-zA-Z0-9]+$ ]]
    echo "Orin workspace: $dest"
    tar czf - board.sh bench | remote "cd '$dest' && tar xzf -"
    remote "cd '$dest' && bash board.sh $seed"
    remote "cd '$dest' && tar czf - results" | tar xzf -
    cmp results/checks.sha bench/checks.sha
)
python3 report.py "$seed"
