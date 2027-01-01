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

## How to apply the sizing rule on the rerun

Committed before the second grid run. Require **65° in both measurements**
at every point, with one unity crossing each. Keep the AC-grounded bench
specified above. Its 1 GH feedback inductor isolates the inverting input
from the output at AC. In the unity-gain follower the output must also drive
that input. Measure its loop gain by series voltage and shunt current
injection with the same external 2 pF. The input load is already on the
schematic, so spending any of the layout reserve on it would understate
the required margin. There is no additional layout allowance.

Compare square capacitor sides of 45 through 52 µm and 1 µm wide resistor
lengths of 26 through 30 µm, in 1 µm increments. This brackets the original
52/27 µm design and the 47–49/28 µm alternatives raised in review. The
search is discrete and makes no claim about intermediate dimensions.

Maximise the minimum slower-edge slew. First screen each pair at the two
opposing phase-margin corners of the first run (hot `ss` / `res_bcs` at
1.08 V and cold `ff` / `res_wcs` at 1.32 V, both at × 0.80). One miss rules
out a pair. Slew at the old worst point (cold `ss` / `res_wcs`, 1.08 V,
× 1.20) bounds each survivor's grid minimum from above. Run the full grid
in descending order of that bound until a qualifying design's measured
minimum equals or beats every remaining bound. Report both step limits
independently.

## Decision

Added after the grid run. Nothing above this line was changed.

- **Capacitor:** one `cap_cmomi`, 52 µm × 52 µm, `mmin=1 mmax=4`,
  `feed=double`, `m=1`. `PLUS` is on the resistor side, towards the first
  stage, and `MINUS` is on `out` ([DR-0002](0002-compensation-capacitor.md)).
  The model gives 2.891 pF.
- **Resistor:** one `rppd`, 1 µm wide and 27 µm long, straight (`b=0`), `m=1`,
  between the first-stage output `o1` and the capacitor. The model gives
  7.05 kΩ at `res_typ` and 27 °C. Its body terminal is on `vss`.
- **No transistor is changed.** All 18 transistor cards of
  `design/netlist/opamp_fc.spice` are identical to those at DR-0004's run
  commit `73331cd`, so every device keeps the `ng` and `m` it had. The
  capacitor is one unit and the resistor one strip. No layout exists yet; a
  layout that draws different counts has to rerun this record.

## Result

Record
[`20270101-195137-550b414`](../../sim/compensation/records/20270101-195137-550b414.md).
All 405 points converged and returned every measurement.

| Quantity | Limit | Worst | At (MOS / resistor / °C / VDD / capacitor scale) | Points missing the limit | |
|---|---|---|---|---|---|
| DC gain | draft ≥ 60 dB | 79.78 dB | `ff` / `res_typ` / 125 / 1.08 V / × 1.20 | 0/405 | met |
| Gain-bandwidth, \|A\|·f at 100 kHz | draft ≥ 4.74 MHz | 8.53 MHz | `ss` / `res_typ` / 125 / 1.08 V / × 1.20 | 0/405 | met |
| Unity-gain frequency | draft ≥ 4.74 MHz | 8.40 MHz | `ss` / `res_bcs` / 125 / 1.08 V / × 1.20 | 0/405 | met |
| Phase margin | ≥ 65° (draft 60° + 5° reserve) | 70.00° | `ss` / `res_bcs` / 125 / 1.08 V / × 0.80 | 0/405 | met |
| Slew rate, slower edge | draft ≥ 7.51 V/µs | **4.72 V/µs** | `ss` / `res_wcs` / −40 / 1.08 V / × 1.20 | **318/405** | **unmet** |
| Step overshoot | ≤ 10 % | 8.12 % | `ss` / `res_bcs` / 125 / 1.08 V / × 0.80 | 0/405 | met |
| Step settling to ±1 % | ≤ 500 ns | 112.5 ns | `sf` / `res_wcs` / 125 / 1.08 V / × 1.20 | 0/405 | met |

At `tt`, `res_typ`, 27 °C, 1.20 V and the capacitor at its model value: 85.5 dB,
14.1 MHz (|A|·f at 100 kHz), 94.7°, 6.30 V/µs.

The step at the points the issue names, all at capacitor × 0.80:

| Point | Phase margin | Overshoot, rise / fall | Settling, rise / fall |
|---|---|---|---|
| Worst phase margin of the grid, and of `res_bcs`: `ss`, 125 °C, 1.08 V | 70.00° | 8.12 % / 0.96 % | 71.0 / 40.0 ns |
| Worst phase margin of `res_typ`: `ss`, 125 °C, 1.08 V | 76.22° | 4.00 % / 0.08 % | 67.5 / 51.5 ns |
| Worst phase margin of `res_wcs`: `ff`, −40 °C, 1.32 V | 70.59° | 0.00 % / 0.00 % | 55.5 / 64.5 ns |

The capacitor has no corner model and no mismatch. Its value was swept through
the instance multiplier: 2.313, 2.891 and 3.469 pF. The resistor ran from
6.11 kΩ (`res_bcs`, −40 °C) to 8.14 kΩ (`res_wcs`, 125 °C).

### Slew rate misses the draft row

318 of 405 points are below 7.51 V/µs. The draft figure is not lowered here.

| Capacitor scale | Slower-edge slew, min–max | Points below 7.51 V/µs |
|---|---|---|
| × 0.80 | 6.87–8.34 V/µs | 48/135 |
| × 1.00 | 5.60–6.82 V/µs | 135/135 |
| × 1.20 | 4.72–5.75 V/µs | 135/135 |

The rising edge is the slower one at all 405 points. The limit is the
**first-stage tail current charging the compensation capacitor**, not the
second stage:

- Rising-edge slew × capacitance is 0.77 to 0.94 of the tail current I(M5)
  (18.5–23.2 µA) at every point. The falling edge is 0.89 to 1.02 of it.
- From capacitor × 1.20 to × 0.80 the rising-edge slew grows by 1.41 to 1.46.
  A 1/Cc law gives 1.50. Second-stage current into the load plus the capacitor
  gives 1.27.
- At the worst point the second stage (38.5 µA into 2 pF + 3.47 pF) would
  allow 7.0 V/µs. The tail current into 3.47 pF allows 5.3 V/µs, and 4.72 was
  measured.

So the compensation choice cannot reach the draft row at these currents. Even
at × 0.80 the worst point is 6.87 V/µs, and a capacitor small enough for
7.51 V/µs at × 1.20 (about 1.6 pF nominal) does not hold the phase margin.
Slew and bandwidth are tied by the input pair: slew ÷ (2π · gain-bandwidth) is
the tail current over the pair's transconductance. The bandwidth is 1.8 times
the draft row at its worst point and the slew is 0.63 times its row, so the
pair has more transconductance per microamp than these two rows ask for
together.

Not evaluated here, because each changes a transistor size or a current and
then needs DR-0004 and the DR-0003 rejection results rerun:

- A narrower input pair at the same current: less transconductance, a smaller
  capacitor for the same margin, more slew. It costs noise and offset.
- More tail and folding current. The supply current is 95.5–114.3 µA against a
  draft ≤ 119.7 µA, so 5.4 µA remains at the worst point.
- A different draft slew row. That is a specification decision for issue #1,
  not for this record.

### The sizing rule was not followed to its end

The rule above takes, among sizes that meet 65° at all 405 points, the one
with the most slew. This size meets 65° with 5.00° to spare, so a smaller
capacitor would also meet it and slew faster. **This size is not the one the
rule selects.**

The size came from single-point runs at the two corners that bind (below),
aimed at 70° there. The aim came from a guessed layout load of 10 to 100 fF on
nine nodes, which cost 2.5° to 5° in the same kind of run: as much as the
whole reserve. That is a second allowance on top of the 5°, it was not in the
targets section, and the guess behind it is not evidence.

In those runs a 49 µm capacitor (about 2.6 pF) with a 28 µm resistor gave
68.3° and 66.6° at the two corners, and was about the smallest that held 65°
at both. It has not been run over the grid. Scaling by 1/Cc, it would lift the
worst slew from 4.72 to about 5.3 V/µs, still below the draft row. Choosing it
needs one more 405-point run.

## Why these sizes

Two corners bind, both with the capacitor at × 0.80, and they pull the
resistor in opposite directions.

- **Hot, slow, low supply, `res_bcs`** (70.00°): the resistor is at its
  smallest, so its zero gives the least phase lead. This corner wants a longer
  resistor.
- **Cold, fast, high supply, `res_wcs`** (70.59°): the resistor is at its
  largest. Above the zero the loop gain stops falling, so the crossing moves
  out to 57.2 MHz, 2.4 times |A|·f at 100 kHz, and towards the non-dominant
  poles. This corner wants a shorter resistor.

A resistor long enough for the first corner is too long for the second unless
the capacitor grows, and a larger capacitor costs slew. `rppd` was taken
because the issue asks for a real PDK resistor model and it has three corner
sections. A resistor that tracks the transistors instead of the sheet
resistance was not evaluated.

## DR-0004 still holds

The compensation devices carry no DC current, and no transistor changed.
Against DR-0004's stored record (`20270101-142830-73331cd`), over all 405
points:

- Supply current differs by less than 0.0001 µA.
- DC gain differs by at most 0.011 dB.
- The largest change of any saturation margin is 0.285 mV, on M8C at `ff`,
  125 °C, 1.32 V (+22.41 mV there, +22.15 mV here).

The 0.285 mV is solver tolerance in DR-0004's deck, not a change in the
circuit. One local run of that deck at `ff`, 125 °C reproduced its +22.41 mV
at ngspice's default tolerance and gave +22.15 mV with `reltol=1e-6`. This
bench gave +22.15 mV at both tolerances, with the ideal and with the real
devices. Those six runs are probes, not recorded evidence. DR-0004's margins
are therefore good to about 0.3 mV. Its +10 mV target is met in this run too:

| Device | Lowest margin over 405 points |
|---|---|
| M7 | +21.42 mV |
| M7C | +29.89 mV |
| M8 | +21.04 mV |
| M8C | +22.15 mV |

This run also uses the default tolerance. At one of its 45 MOS, supply and
temperature points (`tt`, −40 °C, 1.20 V) the nine resistor and capacitor
variants, which share one operating point, differ by up to 0.19 mV in a
margin. The other 44 agree to 0.004 mV.

## Resistor body tie

The xschem symbol's default body net is `sub!`. Inside a subcircuit ngspice
makes that a local node, which a top-level source does not reach. The
schematic sets `body=vss` instead, and the bench refuses a netlist that does
not.

`run.py` asks ngspice for its expanded listing of the loop-gain deck before
each grid run and reads the node on the body terminal of the resistor device
inside `xdut.xrz`. It is node `0`, which the deck drives. As a control, the
same deck with `sub!` on the resistor and a top-level source on `sub!` puts
the body on `xdut.sub!`, and the check refuses it. `klt sim` has no way to
report this; see
[klayout-tools#12543](https://github.com/2AMLogic/klayout-tools/issues/12543).

## What this does not show

- **No layout and no extraction.** The 5° reserve is an allowance taken from
  another circuit. The crossing reaches 57 MHz at the cold corner, where
  wiring capacitance costs more phase than at the sibling's few megahertz.
- **The capacitor model is unvalidated** against silicon, has one value at
  every corner and no mismatch. ± 20 % is a sweep, not a measured spread.
- **Mismatch is off.** No Monte Carlo run of phase margin or slew.
- **Gain margin is not measured.**
- One load (2 pF, no resistor), one input common mode (VDD/2), one step size
  (100 mV) and one closed-loop gain (1).
- Transients use Gear integration. Trapezoidal integration rings on the
  capacitor model's series inductance and made about 1 run in 15 thirty times
  slower; one point compared both ways gave the same edge times to 0.01 %.

## Revisit if

- The extracted netlist shows less than 60° anywhere, or a second 0 dB
  crossing.
- A transistor size or a bias current changes. Then this record and DR-0004
  both need a rerun.
- Issue #1 ratifies a slew, gain-bandwidth or phase-margin row that differs
  from the draft.
- The capacitor's measured spread, once known, is outside ± 20 %.
