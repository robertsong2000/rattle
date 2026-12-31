#!/usr/bin/env bash
# Build a host compiler from a compatible, trusted x86-64 bootstrap seed.
set -euo pipefail
cd "$(dirname "$0")/.."
variant=${1:-native}
case "$variant" in native|llvm) ;; *) echo "usage: $0 [native|llvm]" >&2; exit 2;; esac
seed=$(realpath "${RATTLE_SEED:?Set RATTLE_SEED to the seed directory}")
for part in rattle antt image antt.shims rattle.imports; do test -f "$seed/$part" || { echo "missing seed/$part" >&2; exit 1; }; done
out="${RATTLE_BUILD_ROOT:-$PWD/build/arm64-linux}/$variant"
mkdir -p rattle/build "$out"
out=$(realpath "$out")
src="$PWD/rattle/compiler/backend/arm64/src"
temp=$(mktemp -d "$out/src.XXXXXXXX")
trap 'rm -rf -- "$temp"' EXIT
if [[ $variant == llvm ]]; then
    cp -r "$src/." "$temp/"
    cp arm64-linux/llvm/llvm.rt "$temp/emit/"
    patch --batch --fuzz=0 -d "$temp" -p1 < arm64-linux/llvm/export.patch
    src="$temp"
fi
docker run --rm --init --network none --read-only --tmpfs /tmp --cap-drop ALL \
    --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
    -e JOBS="${JOBS:-4}" -v "$PWD:/src:ro" -v "$out:/src/rattle/build" \
    -v "$src:/src/rattle/compiler/backend/arm64/src:ro" -v "$seed:/seed:ro" \
    -v "$PWD/arm64-linux/bin:/optbin:ro" -w /src/rattle \
    "${RATTLE_BUILD_IMAGE:-rattle-arm64-build:local}" bash /optbin/compiler
