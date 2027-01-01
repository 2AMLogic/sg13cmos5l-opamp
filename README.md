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
Design stage: schematic-sim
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

**A first schematic exists and has been simulated for DC gain and rejection.**
Nothing has been taped out or laid out as an amplifier, and the targets
below are still drafts. The topology (folded-cascode first stage, common-source
second stage) is [proposed, not ratified](spec/decision-records/0003-amplifier-topology.md).
The [revised input pair and compensation](spec/decision-records/0005-compensation.md#slew-revision-for-issue-37)
use a 38 µm square metal-metal capacitor and a 1 µm × 37.5 µm polysilicon
resistor. **All [405 schematic points](sim/compensation/records/20270101-233203-28e14bf.md)
meet the draft 7.51 V/µs slew limit and the 65° phase-margin target.**
The slowest edge is 8.2359 V/µs. Minimum phase margin is 67.72° with the
inverting input at AC ground and 66.90° in the unity-gain follower.

The NMOS stacks meet their [headroom target at all 45 points](sim/dc-gain/records/20270101-233209-28e14bf.md).
With the resized pair, worst CMRR fell from 55.28 to 51.18 dB and PSRR+
from 55.38 to 51.49 dB. Both still clear the draft 50 dB on the
[27-point mismatch grid](sim/dc-gain/records/mc-20270101-233219-28e14bf.md)
at mid-supply.

The nearest existing design is
[sg13g2-opamp](https://github.com/2AMLogic/sg13g2-opamp), a two-stage amplifier
on IHP's SG13G2 process. The transistor models are shared, but its circuit
cannot be copied as it stands: its compensation capacitor is a MIM device, which
SG13CMOS5L does not have, and its topology is already due to be replaced because
its gain, common-mode rejection and supply rejection are too low.

Not here, and what each item waits on:

- **Further verification.** Gain, gain-bandwidth, phase margin, slew rate and
  a unity-gain step are recorded on the schematic, without mismatch. Noise,
  offset and ranges still need amplifier simulations. The
  [simulation harness](sim/README.md) also has a recorded PDK smoke run and an
  input-pair mismatch bench (#2 and #5); that bench is not a measurement of this
  amplifier's offset.
- **No layout.** It waits on a schematic that meets its targets.
- **No 3.3 V version.** The draft is 1.2 V only. The bandgap and the regulator
  core that exist on this process use 3.3 V amplifiers of their own, and this
  block does not replace them. Issue #1 must confirm or change the supply choice.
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

## Target specification (DRAFT — engineering to ratify, see issue #1)

| Parameter | Target | Stretch | Source, and what must be re-derived |
|---|---|---|---|
| Supply | 1.2 V ±10 % (1.08–1.32 V) | 3.3 V version, not opened | [sg13g2-opamp]. To be confirmed in issue #1 |
| Load | 2 pF, no resistive load | — | [sg13g2-opamp], [gf180-opamp], [sky130-opamp] |
| Open-loop DC gain | ≥ 60 dB | ≥ 70 dB | [gf180-opamp], at 3.3 V. sg13g2-opamp ratified only 37.8 dB at 1.2 V, so reaching this needs a new topology |
| Gain-bandwidth | ≥ 4.74 MHz | — | [sg13g2-opamp]. Re-derive with the new capacitor |
| Phase margin | ≥ 60° | — | [sg13g2-opamp], [gf180-opamp]. Must hold after extraction |
| Slew rate | ≥ 7.51 V/µs, slower edge | — | [sg13g2-opamp]. Re-derive with the new capacitor |
| Input-referred noise, 100 Hz–1 MHz | ≤ 108.9 µVrms | — | [sg13g2-opamp]. Re-derive if the input pair changes |
| Input-referred offset | OPEN | — | Statistical row. sg13g2-opamp measures 46.7 mV in simulation (systematic plus 3σ), which is too large to copy as a target |
| Common-mode rejection, mismatch included | ≥ 50 dB | — | [sky130-opamp] proposal; also the direction set in [sg13g2-opamp#332]. That design ratified 26.68 dB, which it marks unverified on its redrawn netlist |
| Supply rejection (PSRR+), DC | ≥ 50 dB | — | The public LMV321 figure cited in [sg13g2-opamp#332]. That design simulated 26.9 dB at worst before its 2026-12-24 netlist redraw and 43.26 dB after it |
| Input common-mode range | OPEN | — | sg13g2-opamp's range missed its own mid-supply bias point at 15 of 45 points. Set after the topology is chosen |
| Output range | OPEN | — | State as an output voltage range, not as headroom. Set after the topology is chosen |
| Supply current, bias reference included | ≤ 119.7 µA | — | [sg13g2-opamp]. Re-derive; a higher-gain topology may need a different split |
| Area | OPEN | — | No sibling has a ratified area row |
| Signoff | DRC and LVS clean; all rows re-checked on the extracted netlist | — | Practice of the sibling blocks |

Temperature is −40 to 125 °C on every row. Grids cover the five MOS corners and
three supplies, and the three resistor corners wherever a resistor is in the
signal path. The metal-metal capacitor has no corner models on this process, so
rows that depend on it need a stated capacitance sweep.

[sg13g2-opamp]: https://github.com/2AMLogic/sg13g2-opamp/blob/main/spec/target-spec.md
[gf180-opamp]: https://github.com/2AMLogic/gf180-opamp/blob/main/spec/target-spec.md
[sky130-opamp]: https://github.com/2AMLogic/sky130-opamp/blob/main/spec/target-spec.md
[sg13g2-opamp#332]: https://github.com/2AMLogic/sg13g2-opamp/issues/332

Issue #1 takes this target spec through review. A separate EE reviewer and a
separate market reviewer, neither the author of the PR or of the design, read centrally pinned
instructions and record their reviews against the PR's current head. Those
reviews are the ratification (2AMLogic/loom#16708); no operator sign-off is
needed. Before merge, `loom-daemon ratification-lane status <PR>` must print
`GATE: PASS` (it also exits successfully on `GATE: HOLD`), and other merge
gates still apply. The operator can veto within 24 hours of the forge merge
timestamp. The review instructions are not stored in this repo, and a new push
to the PR starts the reviews over.

## Repo layout

See the [work plan](WORK_PLAN.md) for the backlog snapshot and the [work log](WORK_LOG.md) for completed work.

```
design/        schematics (xschem)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
sim/           analog testbenches + PVT corner results
spec/          ratified spec + decision records
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
