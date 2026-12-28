# sg13cmos5l-opamp

An operational amplifier on the [IHP SG13CMOS5L](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/dev/ihp-sg13cmos5l) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — xschem + ngspice, with layout, DRC, and LVS through klayout-tools.

It amplifies the difference between two input voltages, and is meant as a
general-purpose building block for feedback circuits that drive small on-chip
capacitive loads.

## Status

```
Area (measured, post-layout): not yet measured
Design stage: spec
```

<!-- The two fields above are correct as they stand for a repo where nothing is
     built yet, so there is nothing to fill in here — only to keep current. They
     are a fixed-location summary a chip-level integrator reads without parsing
     the prose below, so the keys, their spelling, and their order do not change.

     Area (measured, post-layout): the as-built area of a DRC-clean,
     LVS-matched layout, as a number with units (e.g. 1.059 mm²), taken from
     this repo's own committed measurement. Never a target, a plan, or an
     estimate — the ratified bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

**Just opened, specification phase.** Nothing is designed yet, nothing has been
taped out, and nothing has been measured.

The nearest existing design is
[sg13g2-opamp](https://github.com/2AMLogic/sg13g2-opamp), a two-stage amplifier
on IHP's SG13G2 process. The transistor models are shared, but its circuit
cannot be copied as it stands: its compensation capacitor is a MIM device, which
SG13CMOS5L does not have, and its topology is already due to be replaced because
its gain, common-mode rejection and supply rejection are too low.

Not here, and what each item waits on:

- **No schematic.** It waits on a topology decision (issue #4) and a
  compensation capacitor choice (issue #3).
- **No testbench or simulation result.** They wait on issue #2.
- **No layout.** It waits on a schematic that meets its targets.
- **No 3.3 V version.** The draft is 1.2 V only. The bandgap and the regulator
  core that exist on this process use 3.3 V amplifiers of their own, and this
  block does not replace them. The 1.2 V choice is proposed in
  [decision record 0001](spec/decision-records/0001-target-specification.md),
  which names no consumer for it yet.
- **No on-chip bias generator.** The sibling design needs an external 10 µA
  reference current.

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a ratified spec and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using IHP SG13CMOS5L, not just this repo.

## Target specification (PROPOSED)

The full rows, test conditions and pass rules are in
[spec/target-spec.md](spec/target-spec.md), and the reasons in
[decision record 0001](spec/decision-records/0001-target-specification.md).
Nothing below is ratified or measured. Where this summary and the spec differ,
the spec holds.

| Parameter | Limit | Stretch |
|---|---|---|
| Supply | 1.2 V ±10 % (1.08–1.32 V) | 3.3 V version, not opened |
| Load | 2 pF, no resistive load | — |
| Open-loop DC gain | ≥ 60 dB | ≥ 70 dB |
| Gain-bandwidth | ≥ 5 MHz | — |
| Phase margin | ≥ 60° | — |
| Slew rate, slower edge | ≥ 5 V/µs | — |
| Input-referred noise, 100 Hz–1 MHz | ≤ 100 µVrms | — |
| Input-referred offset | ≤ 1 mV systematic; \|mean\| + 3σ ≤ 7 mV with mismatch | ≤ 2.25 mV (3σ) |
| Common-mode rejection, mismatch included (3σ) | ≥ 50 dB | ≥ 60 dB |
| Supply rejection (PSRR+), DC | ≥ 50 dB | ≥ 60 dB |
| Input common-mode range | contains `VDD`/2 ± 0.1 V | 0.2 V to `VDD` − 0.4 V |
| Output range | incremental open-loop gain ≥ 54 dB throughout 0.2 V to `VDD` − 0.2 V | 0.1 V to `VDD` − 0.1 V |
| Supply current, 10 µA bias reference included | ≤ 120 µA | ≤ 85 µA |
| Area | OPEN | — |
| Signoff | DRC and LVS clean; all rows re-checked on the extracted netlist | — |

Temperature is −40 to 125 °C on every row. Grids cover the five MOS corners and
three supplies, and the three resistor corners wherever a resistor is in the
signal or bias path. The metal-metal capacitor has no corner models on this
process, so rows that depend on it sweep its value by at least ±20 %. The sweep
for a MOS capacitor is open.

Issue #1 stays open through ratification. On the ratifying PR, push
`Status: RATIFIED` before requesting review. For partial ratification, mark
only the ratified rows. Independent EE and market reviewers, distinct from
each other and from the PR and design authors, follow the centrally pinned
instructions and record their reviews on that head. A new push requires fresh
reviews. Merge that head after the operator ratifies and `2am/ratification` passes.

## Repo layout

```
design/        schematics (xschem)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
sim/           analog testbenches + PVT corner results
spec/          target spec + decision records
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
