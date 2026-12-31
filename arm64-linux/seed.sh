#!/usr/bin/env bash
# Extract the host bootstrap artifacts from an existing upstream Linux build.
set -euo pipefail
from=$(realpath "${1:?supply the upstream rattle/build directory}")
to=${2:?supply an unused destination}
mkdir "$to"
install -m755 "$from"/{rattle,cargo/release/antt,cargo/x86_64-unknown-linux-musl/release/image} "$to"
install -m644 "$from"/stage2/{antt.shims,rattle.imports} "$to"
(cd "$to" && sha256sum antt image rattle antt.shims rattle.imports)
