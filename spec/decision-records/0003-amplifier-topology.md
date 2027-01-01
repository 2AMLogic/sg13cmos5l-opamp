# DR-0003: amplifier topology

Status: proposed

Issue #4. A topology record: it changes no spec row or bound. The 60 dB gain,
50 dB CMRR and 50 dB PSRR+ figures used here are the **draft** targets (issue
#1 is open); nothing is lowered.

Numbering: 0001 is the target specification (PR #7) and 0002 the compensation
capacitor (PR #10), both still open.

## Decision

A **folded-cascode first stage** (NMOS input pair) followed by an **NMOS
common-source second stage** with a PMOS current-source load, at 1.2 V with
low-voltage devices only. Captured in `design/opamp_fc.sch` with an ideal
compensation capacitor and an ideal series resistor.

## State of the sibling (read at build time, 2026-12-29)

`2AMLogic/sg13g2-opamp` `main` at `7ac8ad65ef1c59c46f2e50e4300f5a4aa3a39929`:
[#332](https://github.com/2AMLogic/sg13g2-opamp/issues/332) is **open**, and
decision records 0001–0015 contain no topology that replaces DR-0001. There is
nothing ratified to adopt, so this repo decides first. #332's operator ruling
names "a cascoded or longer-L tail and load"; options A, B and C below cover
both.

## Device data

`sim/gm-id/records/20261229-054725-538806b.md`: both LV devices, L = 0.13 to
2.08 µm, five corners, −40/27/125 °C, |Vds| = 0.15, 0.3 and 0.6 V (and 0.3 V
with |Vsb| = 0.2 V), pinned PDK `f7bca32`.

**Does SG13G2 data carry over?** At matching conditions (27 °C, |Vds| = 0.6 V,
same L, corner and |Vgs|) yes: Id agrees within 0.1 % and Cgg is identical;
median gm and gds differences are below 0.04 %. Single points differ by up to
6 % in gm and 20 % in gds. The sibling differentiates a 20 mV grid and this
record reads model values, which is the likely cause, but it was not isolated.
The sibling's study does **not** cover other temperatures or Vds, and both
matter: at gm/Id = 16 /V a 1.04 µm NMOS has gm/gds 34 at 0.6 V, 25 at 0.3 V
and 16 at 0.15 V. Its figures must not be used for stacked devices.

## Options

Estimates from `sim/topology/records/20261229-054725-538806b.md`, which prints
the formulas, every input (gm, gds, Vgs, W, L, I, Vds) and the typical and
lowest-gain points. CMRR is the mismatch-inclusive **mean + 3σ** form with
threshold mismatch only, from the pinned PDK's `sg13g2_moslv_mismatch.lib`
(A = 3.9 and 2.2 mV·µm, confirmed by the `input-pair-offset` record). "Worst" is
over five corners and three temperatures at VDD = 1.08 V.

| Option | DC gain dB, tt / worst | CMRR dB, tt / worst | PSRR+ dB, tt / worst | Input range at 1.08 V | Supply µA |
|---|---|---|---|---|---|
| R. sibling, earlier netlist (check) | 44 / 42 | 31 / 31 | 32 / 29 | 0.63–0.66 V | 74 |
| A1. present circuit, L = 1.04 µm | 59 / **57** | 50 / **49** | 51 / **48** | 0.39–0.66 V | 62 |
| A2. present circuit, L = 2.08 µm | 62 / **59.6** | 54 / 52 | 54 / 52 | 0.37–0.64 V | 62 |
| B. telescopic cascode | 77 / 68 | 53 / **48** | 60 / **48** | **none** | 66 |
| B2. telescopic, PMOS second stage | 80 / 71 | 53 / **48** | 51 / **44** | 0.40–0.55 V | 66 |
| **C. folded cascode** | 79 / 65 | 55 / 53 | 61 / 55 | 0.38–0.79 V | 91 |

**Estimator checks.** R takes the sibling's geometry from before its netlist
was redrawn with the layout's fingering on 2026-12-24 (commit `47ee3d29`).
The redraw keeps total widths and lengths and changes the operating point, so
the sibling's records of the two netlists differ. All at the pinned `7ac8ad6`:

| R | Estimate, worst dB | Simulated worst, dB | Netlist simulated |
|---|---:|---:|---|
| Gain | 42.3 | 42.68 (`open-loop-ac` `20261224-224038-47ee3d29`) | redrawn |
| PSRR+ | 29.0 | 43.26 (`cmrr-psrr` `20261224-224019-47ee3d29`) | redrawn |
| PSRR+ | 29.0 | 26.90 (`cmrr-psrr` `20261125-103814-7fb5ff0`) | earlier |

Against the circuit as built now, the PSRR+ estimate is **14.3 dB low**. It
is 2.1 dB high against the earlier netlist, so this comparison gives no stable
size or sign for the PSRR+ error. No mismatch CMRR comparison is made: the
sibling's DR-0015 keeps the 26.68 dB requirement and marks mismatch CMRR
`UNVERIFIED` on the redrawn netlist.

For C, all three estimated minima fall below the simulated minima. At 1.08 V the
differences depend on the point.

| C at 1.08 V | Estimate, dB | Simulation, dB |
|---|---:|---:|
| Gain, ff 125 °C | 65.0 | 69.21 |
| CMRR, ss −40 °C | 54.0 | 55.37 |
| PSRR+, ss −40 °C | 65.5 | 59.97 |
| CMRR, ff 125 °C | 52.9 | 60.22 |
| PSRR+, fs 125 °C | 55.2 | no mismatch run |

The sibling uses a different model release and grid. For C
the estimates assume fixed currents and drain voltages, while the simulated
cascode bias changes with corner and temperature. The rejection minima also
come from different points and the mismatch grid omits fs. We use the raw
estimates for all options. Neither comparison supplies a correction for A2.

- **A1** misses all three draft targets by estimate. **A2** keeps the simple
  circuit with a 62 µA current budget. At ss, 125 °C its estimates are 59.6 dB gain,
  52.4 dB CMRR and 51.7 dB PSRR+. The 0.4 dB gain shortfall is smaller than
  the errors above. A2 could meet all three and remains a lower-current
  alternative worth simulating.
- **B** has no common input range across the grid. **B2** sets the first-stage
  output at VDD − Vsg(g2) with a PMOS second stage. Its range includes 0.54 V,
  with only 9 mV to the upper limit at fs, 125 °C. Its source sits on VDD, so
  supply ripple also drives the second stage: PSRR+ is 50.9 dB at tt, 27 °C and
  43.8 dB at worst (ff, 125 °C). B's worst is 47.9 dB (fs, 125 °C). Both
  telescopic options estimate 47.7 dB CMRR at fs, 125 °C. Each misses both
  50 dB rejection targets.
- **C** is the first choice for development. Compared with A2, C draws 29 µA
  more and improves estimated worst-case gain by 5.4 dB. At 1.08 V it offers
  0.13 V more estimated input span across the grid, with a 0.15 V higher upper
  limit. Its estimated minima clear all three targets and the initial
  schematic simulations below support that choice on their grids. The cascode
  bias risk remains open.

## Simulation of the selected option

Both records describe the present bias circuit. At the worst gain point the
NMOS cascodes are below saturation, so the gain includes their reduced
cascode action. Changing MBNC shifts the operating point and retires both
records as evidence for the revised circuit. Repeat both runs after rework.

### DC gain, 45 points

`sim/dc-gain/records/20261229-054726-538806b.md`: five corners × −40/27/125 °C ×
1.08/1.20/1.32 V, loop closed at DC with the inverting input at AC ground,
mismatch off.

**Worst: 69.21 dB at ff, 125 °C, 1.08 V**, against the draft 60 dB. Highest:
88.65 dB. Supply current 92–114 µA including the 10 µA reference (draft
≤ 119.7 µA). With the ideal compensation the unity-gain frequency spans
10.55–20.95 MHz at 2 pF.

### CMRR and PSRR+ with mismatch

`sim/dc-gain/records/mc-20261231-114329-8f62063.md`: mismatch Monte Carlo of the
same loop, N = 200, corners tt, ss, ff × three temperatures × three supplies,
**VCM = VDD/2 only**, ideal bias current. Ad, Acm and Avdd of each sample are
measured on one amplifier: three decks differ only in the AC drives, share a
seed, and are refused unless their operating points pair. For each sample the
bench takes the
magnitudes |Acm/Ad| and |Avdd/Ad|. For each linear magnitude the reported
rejection is −20·log10(mean + 3·sd), with sd the sample standard deviation.
Folding the ratios before computing σ loses the sign. The sibling's DR-0004
uses linear Acm and a fixed differential gain per point, so its CMRR statistic
differs. The figures here describe these samples and give no yield estimate.

| Quantity | Worst on sampled grid | at | Draft target | Estimate (full grid at 1.08 V) |
|---|---|---|---|---|
| CMRR | **55.37 dB** | ss, −40 °C, 1.08 V | ≥ 50 dB | 53 dB |
| PSRR+ | **59.97 dB** | ss, −40 °C, 1.08 V | ≥ 50 dB | 55 dB |

This supersedes `mc-20261229-060723-538806b`, which took Ad from a different
mismatched amplifier than Acm or Avdd (it gave 55.08 and 60.00 dB). The record
cited here re-analyzes the samples of `mc-20261231-060403-68e6d04` without new
simulation, to correct that record's median columns; its bounds are the same.

The lowest DC gain of any sample is 68.25 dB. Before setting rejection bounds,
include sf and fs in the mismatch grid, sweep the input common-mode range and
repeat with the actual bias reference. The mismatch-off CMRR minimum is
73.69 dB at fs, 125 °C, 1.08 V, a point missing from this Monte Carlo run.

## Comparison with draft targets

The present schematic clears the three draft thresholds on the grids above.
Gain clears 60 dB across all 45 points and misses the 70 dB stretch at ff,
125 °C. The rejection results cover only the 27 sampled points at mid-supply.

## Open in the selected circuit

These are findings, not results against a spec row.

- **NMOS cascode headroom.** M7C is below its model Vdsat at 21 of 45 points.
  This includes every 125 °C point and also 27 °C at `ff` (−30 mV) and `fs`
  (−13 mV), at all three supplies; its lowest is −146 mV at `ff`, 125 °C. M8C
  is also below Vdsat at all 15 points at 125 °C (down to −94 mV at `ff`), and M7 by
  up to 10 mV at `ff`, 125 °C (under 1 mV at `fs`). The record's table names
  only the lowest device per point; the others are in its
  `measurements.json.gz`. Gain stays above 69 dB, but the NMOS cascode bias
  (`MBNC`) needs rework, and M8C's bias needs checking, before any row is
  ratified.
- **Phase margin is 48° to 72°** with the placeholder Cc = 2.5 pF and
  Rz = 3.5 kΩ, below the draft 60° at hot points. Compensation is not designed
  here; the capacitor is DR-0002's subject.
- Noise, slew rate, output range, offset, input range and load drive have not
  been simulated. The input range in the table above is an estimate. The input
  range target is open and this topology decision makes no rail-to-rail claim.
- Sizes are a first pass chosen for DC gain and current.

## Sibling notification

This repo decided first, so a comment on `sg13g2-opamp#332` links this record.
