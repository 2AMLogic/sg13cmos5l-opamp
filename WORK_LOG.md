# Work Log

Chronological record of completed work in this repository, maintained by the Guide role.

Entries are grouped by date, newest first. Each entry references the merged PR or closed issue.

<!-- Maintained automatically by the Guide triage agent. Manual edits are fine but may be overwritten. -->

## Archives

## Entries

### 2027-01-01

- **PR #35**: Self-bias the NMOS cascode mirror to keep both stacks saturated
- **PR #11**: Choose the amplifier topology: folded cascode, with gm/ID data and 45-point DC gain (DR-0003 proposed)
- **Issue #34** (closed): Rework the NMOS cascode bias so M7C and M8C stay saturated across the PVT grid
- **Issue #26** (closed): Champion: Merge-Risk Hold Digest
- **Issue #4** (closed): Measure the transistors and choose a topology that can reach 60 dB of gain and 50 dB of rejection

### 2026-12-31

- **PR #28**: Use the reconciliation point key for PVT matrix coverage
- **PR #29**: Construct the resolved PDK after install validation
- **PR #30**: sim: share .param card formatting between local and fleet simulations
- **PR #31**: refactor(sim): collect local grid results in input order
- **PR #27**: harness: remove the unused allow_unswept_axes bypass
- **PR #22**: docs: reviewer keys ratify, no operator sign-off (loom#16708)
- **PR #10**: Choose the compensation capacitor: cap_cmomi (bench, record, DR 0002 proposed)
- **Issue #25** (closed): Use the reconciliation point key for PVT matrix coverage
- **Issue #18** (closed): Construct the resolved PDK once after install validation
- **Issue #20** (closed): Share SPICE parameter emission across local and fleet simulations
- **Issue #17** (closed): Remove the shared result buffer from local grid runs
- **Issue #23** (closed): Remove the unused allow_unswept_axes bypass from result checking
- **Issue #21** (closed): Align CLAUDE.md's ratification rule with loom#16708: reviewer keys ratify, no operator sign-off
- **Issue #3** (closed): Choose the compensation capacitor: metal-metal or MOS

### 2026-12-30

- **PR #16**: Generate mismatch-off decks only for the two scheduled control sizes
- **PR #15**: fix(sim): use one PDK configuration read for each discovery
- **Issue #12** (closed): Remove 14 unused mismatch-off testbench files from the input-pair offset bench
- **Issue #14** (closed): Use one PDK configuration read for each discovery

### 2026-12-29

- **PR #9**: sim: input-pair offset against gate area, with a proven Monte Carlo bench
- **Issue #5** (closed): Size the input pair from an offset budget, using a Monte Carlo bench that is proved to work

### 2026-12-28

- **PR #8**: Bring up the SG13CMOS5L simulation harness, smoke bench and first DRC run
- **Issue #2** (closed): Get the simulation harness running with one smoke simulation on the real SG13CMOS5L PDK
