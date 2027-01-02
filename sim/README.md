# sim

Testbenches and PVT corner results (ngspice). `harness/` is the shared
sim-harness core (see `harness/README.md`). All commands run from the repo root.

## Cold start

Needs: Linux x86_64, `git`, `curl`, `dpkg-deb`, Python >= 3.10 and ngspice >= 46
(`toolchain.json`; ngspice 42 cannot load the compiled models).

```bash
sim/tools/fetch-pdk.sh    # pinned IHP-Open-PDK commit -> sim/build/IHP-Open-PDK
sim/tools/build-osdi.sh   # checksum-pinned openvaf-r; all six models -> sim/build/osdi
source sim/env.sh         # optional: exports PDK_ROOT, PDK, SG13CMOS5L_OSDI_DIR
```

Skip `fetch-pdk.sh` if an install at the pin already exists (`PDK_ROOT`,
`~/share/pdk` and the fleet PDK store are found). An install is accepted only
if its revision is provably `pdk.json`'s: `.pdk-revision`, git `HEAD`, or the
store's `.pdk-store.json`. It needs both `ihp-sg13cmos5l/` and `ihp-sg13g2/`.
`build-osdi.sh` never writes into the PDK. A `PDK_ROOT` or `PDK` already set for
another process takes precedence and is refused; `unset` them.

## Smoke and corner control

```bash
cd sim
python3 -m harness.cli run smoke --corners tt \
  --subset-reason "PDK smoke: one operating point, not a PVT claim"
python3 -m harness.cli selftest smoke --corners tt,ss
python3 -m unittest discover -s tests      # the refusals; needs no PDK or ngspice
```

`run` solves `smoke/testbench/` at typical, 27 °C, 1.2 V and writes
`smoke/records/<id>.md`, with the executed deck and ngspice log in
`smoke/corners/<id>/`. The record lists the PDK commit, the ngspice version and
the SHA-256 of every model file and OSDI object. Records are append-only. Use
`--no-write` to try things without recording.

`selftest` runs the corners normally and again forced-typical, and passes only if
the process difference appears in the first and vanishes in the second. It
records nothing; its workspace is `smoke/_selftest/`.

The harness exits before simulating on a wrong or unprovable PDK revision
(`PDK_REVISION_MISMATCH`, `PDK_REVISION_UNKNOWN`), a missing sibling
(`SIBLING_MISSING`), missing models (`OSDI_MISSING`) or an old ngspice.

## Input-pair offset (Monte Carlo)

`input-pair-offset/` measures the offset of a differential pair with its mirror
load by device size. `bench.py` writes the fragments, `run.py simulate` runs
them and `run.py report <id>` writes `records/<id>.md` from the stored data
(see the docstring of `run.py`). A
finished record is read-only; `run.py revise <id>` reruns the local decks into a
new record that reuses `<id>`'s verified samples. The loop source is limited to ±0.2 V: an
unlimited ideal source has spurious latched solutions. Monte Carlo goes through
`harness.fleet.run_mc`, which refuses a population with a failed, missing,
repeated, unrequested or non-finite sample. It needs `mm_ok=1` on each device and a `mos_*_mismatch` section.

## gm/ID, DC gain and topology estimates

`gm-id/` sweeps the LV MOS devices (`run.py simulate`, then `run.py report`).
`dc-gain/` runs `design/netlist/opamp_fc.spice` over 45 points (`run.py`) and
under mismatch (`mc.py`); `bench.py` copies the netlist into the fragment.
`topology/estimate.py <gm-id record>` computes the first-order option table.
The two grids are one `klt sim` request each (`onejob.py`).

`mc.py` runs three decks that differ only in the AC drives, so that each
sample's three responses come from one amplifier.
`dc-gain/records/mc-20261229-060723-538806b.md` predates this and paired
responses of different amplifiers; it is superseded by
`mc-20261231-060403-68e6d04.md` (see
[DR-0003](../spec/decision-records/0003-amplifier-topology.md#cmrr-and-psrr-with-mismatch)).
`mc.py --reanalyze <id>` writes a new record from the samples of `<id>` without
simulating; `mc-20261231-114329-8f62063.md` does so to correct the medians of
`mc-20261231-060403-68e6d04.md`.

For the [revised bias](../spec/decision-records/0004-nmos-cascode-bias.md),
the [gain run](dc-gain/records/20270101-142830-73331cd.md) includes all MOS
saturation margins and compares current and gain with the original design.
The [paired mismatch run](dc-gain/records/mc-20270101-142834-73331cd.md)
uses fresh samples. These records predate the smaller input pair. For the
current schematic see the [45-point headroom run](dc-gain/records/20270101-233209-28e14bf.md)
and [paired mismatch run](dc-gain/records/mc-20270101-233219-28e14bf.md).
To repeat both, commit the regenerated netlist and bench first, then run
`python3 dc-gain/run.py` and `KLT_SIM_MAX_WORKERS=1 python3 dc-gain/mc.py`
from `sim/`. The nine mismatch jobs run concurrently.

## Compensation

`compensation/` measures open-loop gain, follower loop gain, slew and a
unity-gain step of `design/netlist/opamp_fc.spice` over 405 points, with
5 MOS corners × 3 resistor
corners × 3 supplies × 3 temperatures × the capacitor at 0.80 / 1.00 / 1.20 of
its model value. The limits are in
[DR-0005](../spec/decision-records/0005-compensation.md).

The [49 µm baseline](compensation/records/20270101-214034-1627ead.md) and
[38 µm slew revision](compensation/records/20270101-233203-28e14bf.md) used
ngspice 47 and `klt` commit `e529ab2cdb5c` with `KLT_SIM_BACKEND=local-parallel`
and `KLT_SIM_MAX_WORKERS=3`. The compensation and revised mismatch requests
use paths relative to the request file for the OSDI objects built by
`sim/tools/build-osdi.sh`.

```bash
cd sim
python3 compensation/bench.py     # decks from design/netlist; commit them
python3 compensation/screen.py    # original sizing screen on the archived circuit
python3 compensation/screen.py --slew   # compare input pairs, prints CSV
python3 compensation/run.py       # tie check, four klt sim requests, record
python3 compensation/run.py --report <id>      # summary from stored data
python3 compensation/run.py --reanalyze <id>   # new record from stored data
```

- The original screen compares 40 Cc/Rz pairs from DR-0005. `--slew` tests
  six pairs on both the 49 µm run's transistor sizing and the current
  testbench. In both screens, `eligible` means both margins pass at two
  corners. The single slew result bounds the grid minimum from above.
- In `ac`, the 1 GH feedback inductor isolates the inverting input from
  the output at AC. The `transfer` measurement of `v(out)/v(inp)` uses
  continuous phase at the first falling unity crossing and counts crossings
  in both directions. In `follower`, the output also drives the input gate.
  The two AC passes of `klt sim`'s `tian` measurement inject a voltage in
  series and a current into the input, one at a time. The 65° target applies
  to both benches, each with one unity crossing and a 2 pF external load.
- One amplifier per deck and one ngspice run per grid point. Supply is the
  request's `corners.supply_v`, the capacitor scale its `corners.params`, and
  each MOS × resistor corner one `corners.process` entry. `onejob.py` is not
  used: it folds the supplies into the deck.
- The capacitor has no corner model. `bench.py` rewrites its multiplier to
  `{ccscale}`. The `ac` deck also measures stand-alone copies of the capacitor
  and resistor so the record shows the values that were simulated.
- Missing or invalid measurements, a crossing count other than one, or
  drift above 0.1 % of the step over the last 100 ns of either level fail
  the point. The runner saves the failure record and exits nonzero. A
  complete run that misses a design target still exits zero and reports
  the miss. The same exit codes apply to `--report` and `--reanalyze`.
- Before writing a reanalysis, the runner regenerates the decks in memory
  from the current netlist and compares them with the archived decks.
  Use `--report` to inspect an older design. The two original runs used
  wrapped AC phase and checked only falling crossings. Their summaries
  retain that calculation and flag its limitations.
- The transient decks use Gear integration. The `cap_cmomi` model has series
  inductance. With the default trapezoidal method about one run in fifteen took
  30 times longer. Edge times agreed to 0.01 % at the one point compared.
- Before submitting, `run.py` reads ngspice's expanded listing of the loop-gain
  deck and checks that the resistor body inside the amplifier is on a driven
  node. It also runs the `sub!` default as a control and stops if that passes.
  These two local `ngspice -b` calls only expand the decks
  ([klayout-tools#12543](https://github.com/2AMLogic/klayout-tools/issues/12543)).
- The batch backend retries capacity refusals after cancelling the refused job.
  The record flags completed jobs reused by `--reuse-matching`.

## Shared workers

When `KLT_SIM_BACKEND` is set to a remote backend, a grid of more than one point
goes through `klt sim` (`harness/fleet.py`) instead of looping ngspice. The job
ships this host's model files and OSDI objects (`stage_model_inputs`). The
request and envelope are kept as each point's deck and log, and the envelope's
`environment.staged_model_inputs` hashes what was shipped. It also names the
worker's ngspice version; a record's `ngspice` line is the submitting host's.
