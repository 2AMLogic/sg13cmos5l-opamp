# Source me:  source sim/env.sh
# Exports PDK_ROOT, PDK and SG13CMOS5L_OSDI_DIR for the install pinned in
# sim/pdk.json, or returns 1 with a named error. The search and the revision
# check live in harness/pdk.py, so the shell and the harness cannot disagree.
# shellcheck shell=bash
_sim_dir="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
if _sim_env="$(cd "${_sim_dir}" && python3 -m harness.pdk)"; then
  eval "${_sim_env}"
  unset _sim_dir _sim_env
else
  unset _sim_dir _sim_env
  return 1
fi
