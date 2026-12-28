#!/usr/bin/env bash
# Compile the PDK's own Verilog-A compact models to OSDI, into sim/build/osdi
# (or $SG13CMOS5L_OSDI_DIR). The PDK install is only read, never written.
# Compiler and libLLVM pins are those of 2AMLogic/sg13g2-bandgap
# sim/tools/build-osdi.sh @ 66f9d846; the model list is the PDK's
# openvaf-compile-va.sh. Linux x86_64 only; other platforms set $OPENVAF to a
# working openvaf-r.
set -euo pipefail
SIM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../env.sh
source "${SIM_DIR}/env.sh"
OUT="${SG13CMOS5L_OSDI_DIR}"
CACHE="${SIM_DIR}/build/tools"
VA="${PDK_ROOT}/${PDK}/libs.tech/verilog-a"

fetch() {  # url sha256 destination
  [[ -f "$3" ]] || { curl -fsSL -o "$3.part" "$1" && mv "$3.part" "$3"; }
  echo "$2  $3" | sha256sum -c --quiet - || { rm -f "$3"; echo "build-osdi: checksum mismatch for $1" >&2; exit 4; }
}

if [[ -z "${OPENVAF:-}" ]]; then
  [[ "$(uname -s)/$(uname -m)" == Linux/x86_64 ]] \
    || { echo "build-osdi: no pinned compiler for this platform; set OPENVAF=/path/to/openvaf-r" >&2; exit 3; }
  mkdir -p "${CACHE}"
  tag=v24.0.1mob
  name="openvaf-r-${tag}-linux-x86_64"
  fetch "https://github.com/OpenVAF/OpenVAF-Reloaded/releases/download/${tag}/${name}.tar.gz" \
    3297e32f68becf5e0d4709d7f731d7d26f87f88dc136041334677d3ab36279e3 "${CACHE}/${name}.tar.gz"
  # The release expects a system LLVM 21; unpack Ubuntu noble's without root.
  fetch 'https://apt.llvm.org/noble/pool/main/l/llvm-toolchain-21/libllvm21_21.1.8~++20251221032922+2078da43e25a-1~exp1~20251221153059.70_amd64.deb' \
    f1f058fff19f9d711c32b9efe5cd473dd2f0e7d5338d082fa5a25858322048cd "${CACHE}/libllvm21.deb"
  tar -xzf "${CACHE}/${name}.tar.gz" -C "${CACHE}"
  dpkg-deb -x "${CACHE}/libllvm21.deb" "${CACHE}/libllvm21"
  export LD_LIBRARY_PATH="${CACHE}/libllvm21/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
  OPENVAF="${CACHE}/${name}/bin/openvaf-r"
fi

mkdir -p "${OUT}"
for entry in psp103:psp103 psp103_nqs:psp103 r3_cmc:r3_cmc mosvar:mosvar cap_cmomi:cap_cmomi cap_cmomf:cap_cmomf; do
  model="${entry%:*}"
  (cd "${VA}/${entry#*:}" && "${OPENVAF}" -D__NGSPICE__ -o "${OUT}/${model}.osdi" "${model}.va")
done
echo "build-osdi: objects in ${OUT}"
