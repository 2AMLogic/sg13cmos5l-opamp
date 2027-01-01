# DR-0005: compensation

Status: proposed

The [slew revision for issue #37](#slew-revision-for-issue-37) supersedes
the original input-pair and compensation sizes below. The limits still apply.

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

The second run uses the sizing rule recorded in `20cf136` and the original
targets from `a45db51`.

- **Capacitor:** one `cap_cmomi`, 49 µm × 49 µm, `mmin=1 mmax=4`,
  `feed=double`, `m=1`. `PLUS` is on the resistor side, towards the first
  stage, and `MINUS` is on `out` ([DR-0002](0002-compensation-capacitor.md)).
  The model gives 2.607 pF.
- **Resistor:** one `rppd`, 1 µm wide and 28 µm long, straight (`b=0`), `m=1`,
  between the first-stage output `o1` and the capacitor. The model gives
  7.31 kΩ at `res_typ` and 27 °C. Its body terminal is on `vss`.
- **No transistor is changed.** All 18 transistor cards of
  `design/netlist/opamp_fc.spice` are identical to those at DR-0004's run
  commit `73331cd`, so every device keeps the `ng` and `m` it had. The
  capacitor is one unit and the resistor one strip. No layout exists yet; a
  layout that draws different counts has to rerun this record.

## Result

The [49/28 µm run](../../sim/compensation/records/20270101-205622-9c720c6.md)
superseded the [52/27 µm run](../../sim/compensation/records/20270101-195137-550b414.md).
The earlier choice spent slew on a second layout allowance and measured
phase margin only with the input at AC ground.

The [repeat at 49/28 µm](../../sim/compensation/records/20270101-214034-1627ead.md)
corrects the AC measurement. The earlier bench used wrapped phase and
compared the first and last falling crossings. It could miss a rising
crossing or report a negative margin as positive. The repeat uses
`klt`'s `transfer` measurement of `v(out)/v(inp)` with continuous phase
and counts both crossing directions. Each loop crosses unity once at
every point from 1 Hz to 1 GHz. The AC margins changed by less than
0.0003°. Interpolating against log frequency moved the minimum unity-gain
frequency from 9.29 to 9.28 MHz.

| Quantity | Limit | Worst | At (MOS / resistor / °C / VDD / capacitor scale) | Points missing the limit | |
|---|---|---|---|---|---|
| DC gain | draft ≥ 60 dB | 79.78 dB | `ff` / `res_typ` / 125 / 1.08 V / × 1.20 | 0/405 | met |
| Gain-bandwidth, \|A\|·f at 100 kHz | draft ≥ 4.74 MHz | 9.45 MHz | `ss` / `res_wcs` / 125 / 1.08 V / × 1.20 | 0/405 | met |
| Unity-gain frequency | draft ≥ 4.74 MHz | 9.28 MHz | `ss` / `res_bcs` / 125 / 1.08 V / × 1.20 | 0/405 | met |
| Phase margin, AC-grounded | ≥ 65° | 66.62° | `ff` / `res_wcs` / −40 / 1.32 V / × 0.80 | 0/405 | met |
| Phase margin, follower | ≥ 65° | 65.97° | `ss` / `res_bcs` / 125 / 1.08 V / × 0.80 | 0/405 | met |
| Slew rate, slower edge | draft ≥ 7.51 V/µs | **5.20 V/µs** | `ss` / `res_wcs` / −40 / 1.08 V / × 1.20 | **270/405** | **unmet** |
| Step overshoot | ≤ 10 % | 9.84 % | `ss` / `res_bcs` / 125 / 1.08 V / × 0.80 | 0/405 | met |
| Step settling to ±1 % | ≤ 500 ns | 102.0 ns | `sf` / `res_wcs` / 125 / 1.08 V / × 1.20 | 0/405 | met |

At `tt`, `res_typ`, 27 °C, 1.20 V and the capacitor at its model value,
gain is 85.5 dB, gain-bandwidth is 15.6 MHz (|A|·f at 100 kHz), phase margin
is 91.34° AC-grounded and 89.65° in the follower, and slew is 6.92 V/µs.

The capacitor has no corner model and no mismatch. The multiplier sweep
gives 2.086, 2.607 and 3.128 pF. Resistance ranges from 6.34 kΩ
(`res_bcs`, −40 °C) to 8.44 kΩ (`res_wcs`, 125 °C).

### Phase margin and the unity-gain step

Within each resistor corner the two benches reach their minima at the
same point, always at capacitor × 0.80. The grid minima occur in different
resistor corners. Δ compares the follower to the AC-grounded bench at the
same point. Across all 405 points it ranges from −2.42° to +1.27°.

| Worst point per resistor corner | AC-grounded | Follower | Δ | Overshoot, rise / fall | Settling, rise / fall |
|---|---|---|---|---|---|
| `res_bcs`, `ss`, 125 °C, 1.08 V | 68.26° | **65.97°** | −2.29° | 9.84 % / 1.41 % | 66.0 / 57.0 ns |
| `res_typ`, `ss`, 125 °C, 1.08 V | 74.29° | 71.93° | −2.36° | 5.53 % / 0.12 % | 64.0 / 44.5 ns |
| `res_wcs`, `ff`, −40 °C, 1.32 V | **66.62°** | 67.53° | +0.91° | 0.00 % / 0.00 % | 49.0 / 59.0 ns |

At the worst follower point a two-pole approximation at 65.97° predicts
about 4 % overshoot on either edge. The 100 mV rising step leaves just
0.16 percentage points below the 10 % limit. The earlier 52/27 µm design
also showed a split (8.12 % / 0.96 %), far from the 1.44 % predicted
from its AC-grounded 70° or 2.76 % from its loaded 67.77°.

A [step-size check](../../sim/compensation/records/20270101-205622-9c720c6.md#step-size-check)
at that hot corner with tighter solver tolerances found 4.14 % / 4.05 %
at 1 mV and 9.82 % / 1.41 % at 100 mV for 49/28 µm. The asymmetry grows
with amplitude, consistent with large-signal behaviour. The small-signal
margin alone cannot predict it. The check does not isolate a device.

### Slew rate misses the draft row

Slew is below 7.51 V/µs at 270 of 405 points. The rising edge is slower
at every point. All 135 points at × 0.80 meet the row, the lowest by just
0.0044 V/µs before rounding.

| Capacitor scale | Slower-edge slew, min–max | Points below 7.51 V/µs |
|---|---|---|
| × 0.80 | 7.5144–9.1382 V/µs | 0/135 |
| × 1.00 | 6.1676–7.4929 V/µs | 135/135 |
| × 1.20 | 5.2022–6.3329 V/µs | 135/135 |

The evidence points to the first-stage tail current charging Cc as a likely
limit. Rising slew times Cc ranges from 0.75 to 0.93 of the DC tail current
I(M5) (18.5–23.2 µA). Falling slew times Cc ranges from 0.90 to 1.02 of it.
Reducing Cc from × 1.20 to × 0.80 increases rising slew by a factor of
1.39–1.45. Charging Cc alone at constant current predicts 1.50, while
charging Cc and the 2 pF load together predicts 1.26.

At the worst point, I(M5) divided by 3.128 pF gives 5.90 V/µs. The
second-stage estimate using I(M10) of 38.5 µA into 2 pF plus 3.128 pF
gives 7.51 V/µs. The measured value is 5.20 V/µs. These DC estimates
cannot isolate the transient current paths.

[Issue #37](https://github.com/2AMLogic/sg13cmos5l-opamp/issues/37) tracks
the shortfall. A narrower input pair or more tail and folding current
would need fresh DR-0004 headroom and DR-0003 rejection checks. Supply
current is 95.5–114.3 µA against a draft ceiling of 119.7 µA. Any change
to the draft belongs in issue #1.

## Why these sizes

The [screen](../../sim/compensation/corners/20270101-214034-1627ead/screen.csv)
ruled out 30 of 40 pairs on phase margin. The table shows the points that
decide between nearby sizes. Each margin cell lists AC-grounded / follower.
The slew column is the upper bound at the one cold, slow point defined above.

| Cc side / Rz length (µm) | Hot margin | Cold margin | Slew (V/µs) |
|---|---|---|---|
| 48 / 28 | 66.42° / **64.12°** | 65.90° / 66.75° | 5.476 |
| 48 / 29 | 67.96° / 65.64° | **63.44° / 64.46°** | 5.475 |
| 49 / 27 | 66.65° / **64.38°** | 69.15° / 69.87° | 5.203 |
| **49 / 28** | **68.26° / 65.97°** | **66.62° / 67.53°** | **5.202** |
| 49 / 29 | 69.83° / 67.51° | **64.08°** / 65.16° | 5.202 |
| 50 / 27 | 67.80° / 65.54° | 69.65° / 70.41° | 5.033 |
| 52 / 27 | 70.00° / 67.77° | 70.59° / 71.42° | 4.715 |

**49 / 28 µm wins within this search.** Its full-grid minimum of 5.2022 V/µs
equals its bound. The next highest bound among qualifying candidates is
5.0325 V/µs (50 / 27 µm). The new minimum improves on the earlier
4.7153 V/µs by 10.3 %. No pair in the search meets both phase-margin
requirements and the draft slew row.

The two corners pull Rz in opposite directions. At hot `ss` / `res_bcs`,
a longer strip adds phase lead. At cold `ff` / `res_wcs`, a longer strip
pushes the crossing towards the non-dominant poles. With the chosen strip,
the cold AC crossing is already at 60.3 MHz, 2.32 times |A|·f at 100 kHz.
The follower crosses at 56.3 MHz there. The choice of `rppd` gives three
PDK resistor corners. Other resistor types were outside this search.

## DR-0004 still holds

The compensation devices carry no DC current, and no transistor changed.
Against DR-0004's stored record (`20270101-142830-73331cd`), over all 405
points:

- Supply current differs by less than 0.0001 µA.
- DC gain differs by at most 0.011 dB.
- The largest change of any saturation margin is 0.2852 mV, on M4C at `ff`,
  125 °C, 1.32 V (+477.3161 to +477.6013 mV). At that point M8C changes
  by 0.2631 mV (+22.4125 to +22.1494 mV).

Solver tolerance can explain the M8C difference. A probe of DR-0004's
deck at `ff`, 125 °C reproduced +22.41 mV at ngspice's default tolerance
and gave +22.15 mV with `reltol=1e-6`. The earlier compensation bench gave
+22.15 mV at both tolerances with the ideal and real devices. Those probes
were outside the recorded grid. The new run meets DR-0004's +10 mV target.

| Device | Lowest margin over 405 points |
|---|---|
| M7 | +21.42 mV |
| M7C | +29.89 mV |
| M8 | +21.04 mV |
| M8C | +22.15 mV |

The new AC run uses the default tolerance. At each of the 45 MOS, supply
and temperature points, the nine resistor and capacitor variants agree
within 0.00011 mV in the stored saturation margins.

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
  another circuit. The AC crossing reaches 60.3 MHz at the cold corner, where
  wiring capacitance costs more phase than at the sibling's few megahertz.
- **The capacitor model is unvalidated** against silicon, has one value at
  every corner and no mismatch. ± 20 % is a sweep, not a measured spread.
- **Mismatch is off.** No Monte Carlo run of phase margin or slew.
- **Gain margin is not measured.**
- The grid covers one load (2 pF, no resistor), one input common mode
  (VDD/2), one step size (100 mV) and one closed-loop gain (1).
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

## Slew revision for issue #37

### Design and checks before the new grid run

The 49/28 µm result above is the baseline on main at `9117455`.
Replaying [the stored measurements](../../sim/compensation/records/20270101-214034-1627ead.md)
confirms 270 misses. Issue #1 is still open. Keep the draft 7.51 V/µs
limit, the open-loop edge measurement and **both** 65° requirements.
Keep the step, gain, bandwidth and current checks. Repeat the DR-0004
headroom grid and the DR-0003 paired rejection experiment because the
input devices change.

Try a **38 µm square Cc**, **1 × 37.5 µm Rz** and **15 × 2.08 µm M1
and M2** (two 7.5 µm fingers each, `m=1`). Keep the compensation device
types, connections and body tie, the other 16 transistors and the
10 µA reference. This revisits the input pair outside the fixed-transistor
search above. It makes no claim of an optimum.

- Reduce the charge needed for a given output excursion. At the old
  worst point, scaling the old 3.128 pF by 5.2022/7.51 suggests at most
  2.17 pF at × 1.20 if charging current stays constant. Allow some
  room for the output load and the change in operating point.
- Reducing Cc alone also raises loop bandwidth. Lower the input pair's
  W/L to reduce transconductance at the existing tail bias. Doubling L
  while quartering W retains half the original gate area. The smaller
  area increases mismatch risk. Offset and noise need separate measurements.
- Increase Rz to restore phase lead at hot `ss`. Check the cold `ff`
  crossing as well, since increasing Rz there costs phase margin.

### What changed the limiting corners

The [controlled comparison](../../sim/compensation/corners/20270101-233203-28e14bf/slew-screen.csv)
uses the two input pairs with the same six Cc/Rz combinations. Run
`python3 compensation/screen.py --slew` from `sim/`. Hot and cold are
the two × 0.80 margin corners defined above. The slew column uses cold
`ss`, `res_wcs`, 1.08 V, × 1.20. Margin cells give AC-grounded / follower.

| M1/M2 W/L (µm) | Cc side / Rz length (µm) | Hot (°) | Cold (°) | Slower edge (V/µs) |
|---|---|---|---|---|
| 60/1.04 | 49 / 28 | 68.26 / 65.97 | 66.62 / 67.53 | 5.2022 |
| 60/1.04 | 38 / 28 | 49.76 / 47.52 | 57.90 / 58.13 | 8.2514 |
| 60/1.04 | 38 / 37.5 | 60.55 / 58.28 | 40.62 / 42.18 | 8.2377 |
| 15/2.08 | 38 / 28 | 59.80 / 57.79 | 80.02 / 78.48 | 8.2506 |
| 15/2.08 | 38 / 37 | 68.58 / 66.45 | 68.63 / 68.23 | 8.2367 |
| **15/2.08** | **38 / 37.5** | **69.03 / 66.90** | **67.72 / 67.36** | **8.2359** |
| 15/2.08 | 38 / 38 | 69.47 / 67.34 | 66.80 / 66.48 | 8.2352 |

Reducing Cc alone fixes slew at the old limiting point but loses margin
at both ends. The resized pair restores cold margin, leaving room to
lengthen Rz for the hot corner. Of the three passing lengths around
37.5 µm, the middle one has the largest minimum margin in this screen.
Their slew results differ by less than 0.002 V/µs.

At the old slew corner the modelled Cc drops from 3.1284 to 1.8551 pF
and M5's DC current **falls** from 18.46 to 17.80 µA. The change in
capacitance explains the improvement without requiring extra tail bias.
The DC current alone cannot identify all transient current paths. At
typical process, 27 °C and 1.20 V, |A|·f at 100 kHz changes only from
15.62 to 15.68 MHz at nominal Cc.

### Verification on the resized pair

Use the [schematic](../../design/opamp_fc.sch) and
[matching export](../../design/netlist/opamp_fc.spice) at `28e14bf`.
`klt netlist --check` reproduced the export. The
[405-point record](../../sim/compensation/records/20270101-233203-28e14bf.md)
includes both edges at each point and links the requests, decks and
[stored timings and loop measurements](../../sim/compensation/corners/20270101-233203-28e14bf/measurements.json.gz).

Use the #6 open-loop test into 2 pF without a resistive load. Drive
the inputs ±0.3 V in antiphase about VDD/2. On each output edge take
0.30 V divided by the time between VDD/2 − 0.15 V and VDD/2 + 0.15 V.
Compare the smaller absolute slope before rounding. Rising is slower
at every point. Both minima occur at `ss`, `res_wcs`, −40 °C, 1.08 V,
Cc × 1.20. The rise takes 36.4258 ns and the fall 30.8968 ns.

| Cc scale | Modelled pF | Minimum rise (V/µs) | Minimum fall (V/µs) | Below 7.51 V/µs |
|---|---|---|---|---|
| 0.80 | 1.2367 | 10.1367 | 14.8241 | 0/135 |
| 1.00 | 1.5459 | 9.2854 | 11.7402 | 0/135 |
| 1.20 | 1.8551 | **8.2359** | 9.7097 | 0/135 |

Both 1 Hz–1 GHz sweeps have **one 0 dB crossing at every point**.
All 405 margins in each loop clear 65° before rounding.

| Loop | Minimum margin | MOS / resistor / °C / VDD / Cc scale |
|---|---|---|
| Inverting input at AC ground | 67.7151° | `ff` / `res_wcs` / −40 / 1.32 V / × 0.80 |
| Follower including input gate load | 66.8964° | `ss` / `res_bcs` / 125 / 1.08 V / × 0.80 |

The 100 mV follower step meets both limits at all 405 points. The
largest overshoot is 7.18% at the worst follower margin. The longest
settling time is 97.5 ns at `sf`, `res_wcs`, 125 °C, 1.08 V, × 1.20.

### Headroom and rejection tradeoffs

The [earlier headroom](../../sim/dc-gain/records/20270101-142830-73331cd.md)
and [paired rejection](../../sim/dc-gain/records/mc-20270101-142834-73331cd.md)
figures at `73331cd` apply only to the original input pair. Use these
reruns for the new sizing.

- [DR-0004 headroom](../../sim/dc-gain/records/20270101-233209-28e14bf.md)
  across 45 points gives minimum margins of +23.57, +32.30, +22.76
  and +18.30 mV for M7, M7C, M8 and M8C respectively. All clear +10 mV.
  Minimum gain drops from 79.78 to 75.87 dB. Supply current including the
  reference is 95.51–114.28 µA.
- [DR-0003 paired rejection](../../sim/dc-gain/records/mc-20270101-233219-28e14bf.md)
  uses 200 matched draws per point, at `tt`, `ss` and `ff` × three
  temperatures × three supplies. Worst CMRR drops from 55.28 to 51.18 dB
  and PSRR+ from 55.38 to 51.49 dB, both at `ss`, −40 °C and 1.08 V.
  These mean + 3σ bounds on linear ratios still clear the draft 50 dB
  at VCM = VDD/2 with an ideal reference. They leave little margin.
  This sample excludes `sf`, `fs` and common-mode excursions.

The slew and margin results use the schematic with mismatch off.
Extraction, noise and amplifier offset remain open. Recheck the slew
measurement if issue #1 ratifies a different voltage window or limit.
