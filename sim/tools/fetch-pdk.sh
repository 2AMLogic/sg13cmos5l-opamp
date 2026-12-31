#!/usr/bin/env bash
# Sparse checkout of the pinned IHP-Open-PDK commit into sim/build/IHP-Open-PDK.
set -euo pipefail
SIM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
read -r url rev < <(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["source"], d["revision"])' "${SIM_DIR}/pdk.json")
dest="${SIM_DIR}/build/IHP-Open-PDK"
mkdir -p "${dest}"
git -C "${dest}" init -q
git -C "${dest}" sparse-checkout set \
  ihp-sg13g2/libs.tech/ngspice ihp-sg13g2/libs.tech/verilog-a \
  ihp-sg13cmos5l/libs.tech/ngspice ihp-sg13cmos5l/libs.tech/verilog-a \
  ihp-sg13g2/libs.tech/xschem ihp-sg13cmos5l/libs.tech/xschem
git -C "${dest}" fetch -q --depth 1 --filter=blob:none "${url}" "${rev}" 2>/dev/null \
  || git -C "${dest}" fetch --depth 1 "${url}" "${rev}"
git -C "${dest}" remote get-url origin >/dev/null 2>&1 || git -C "${dest}" remote add origin "${url}"
git -C "${dest}" config remote.origin.promisor true
git -C "${dest}" config remote.origin.partialclonefilter blob:none
git -C "${dest}" checkout -q "${rev}"
echo "fetch-pdk: ${dest} at $(git -C "${dest}" rev-parse HEAD)"
