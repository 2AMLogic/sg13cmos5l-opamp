# DR-0005: compensation

Status: proposed

Issue #6. A process record: it chooses the compensation devices and the margin
they are designed to. It changes no spec row or bound. The 60° phase margin,
4.74 MHz gain-bandwidth, 7.51 V/µs slew and 60 dB gain figures used here are
the **draft** README rows (issue #1 is open, PR #7 is held); nothing is lowered.

Numbering: 0001 is reserved for the target specification (PR #7).

## Targets set before the grid run

This section was committed before the first 405-point run. It is not edited
afterwards; results are in the sections below it.

### Phase-margin reserve: 5°

Every schematic point must show **at least 65.00°** (the draft 60° plus a 5°
reserve held for layout), compared before rounding.

Why 5°. The sibling's costs are the only measured ones available:

- **Extraction:** 60.46° on the schematic became 59.81° after extraction, a
  loss of 0.65° at its worst corner
  ([sg13g2-opamp#767](https://github.com/2AMLogic/sg13g2-opamp/issues/767)).
- **Drawn fingering:** redrawing lumped devices with the layout's `ng` / `m`
  moved phase margin by −1.7° to −3.7°
  ([sibling DR-0008](https://github.com/2AMLogic/sg13g2-opamp/blob/66fbeebc1f424e7330f913ee222bc137a0458571/spec/decision-records/0008-drawn-fingering-device-representation.md)).

Their sum is 4.35°, rounded up to 5°. This schematic already carries the `ng`
and `m` that will be drawn, so the fingering cost should not be paid again; it
is kept in the reserve because this circuit has nodes the sibling does not (the
folding nodes, the cascode outputs and the node between the resistor and the
capacitor), and no layout exists to say what they cost. 5° is also the
schematic design target PR #7 proposes. It is an allowance, not a guarantee:
the extracted netlist decides.

The reserve applies with the resistor at each of its three corners and the
capacitor at each of its three scales. If the worst point misses 65°, the
record says so and the reserve stays.

### Unity-gain step: overshoot ≤ 10 %, ±1 % band within 500 ns

A 100 mV step about VDD/2 (VDD/2 − 50 mV to VDD/2 + 50 mV and back), unity-gain
follower, 2 pF load.

- **Overshoot limit: 10 % of the step**, on either edge. A two-pole loop
  overshoots 8.8 % at 60° of phase margin and 10 % at about 59°. A point that
  meets its phase margin and still overshoots more is showing something the AC
  number hides.
- **Settling band: ±1 % of the step (±1 mV)** about the level the output
  settles to, entered for good **within 500 ns** of the input edge. At the
  draft 4.74 MHz a single-pole response needs 4.6 time constants, 155 ns; the
  limit is about three times that, which leaves room for the slewing at the
  start of the step and for a slow tail from the resistor's zero.

These two are design limits of this record, not specification rows.

### Grid and pass rules

- 5 MOS corners × 3 resistor corners × −40 / 27 / 125 °C × 1.08 / 1.20 / 1.32 V
  × capacitor at 0.80 / 1.00 / 1.20 of its model value
  ([DR-0002](0002-compensation-capacitor.md)): **405 points**, 2 pF load, loop
  broken with the inverting input at AC ground.
- DC gain, gain-bandwidth, phase margin and slew (slower edge) at every point,
  against the draft rows. The unity-gain step runs at every point too; the
  points the issue names (worst phase margin of the grid and of each resistor
  corner) are reported first.
- A point that is missing, does not converge, or lacks a measurement is a
  failed point.
- Sizing rule: among sizes that meet 65° at all 405 points, take the one with
  the most slew. If none meets both 65° and the draft slew, keep the phase
  margin and report the slew miss.
