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
| R. sibling as built (check) | 44 / 42 | 31 / 31 | 32 / 29 | 0.63–0.66 V | 74 |
| A1. present circuit, L = 1.04 µm | 59 / **57** | 50 / **49** | 51 / **48** | 0.39–0.66 V | 62 |
| A2. present circuit, L = 2.08 µm | 62 / **59.6** | 54 / 52 | 54 / 52 | 0.37–0.64 V | 62 |
| B. telescopic cascode | 77 / 68 | 53 / **48** | 60 / **48** | **none** | 66 |
| B2. telescopic, PMOS second stage | 80 / 71 | 53 / **48** | 60 / **48** | **none** | 66 |
| **C. folded cascode** | 79 / 65 | 55 / 53 | 61 / 55 | 0.38–0.79 V | 91 |

**How far to trust them.** Row R reproduces the sibling's simulated figures to
0.4 dB in gain (42.67 dB), and is optimistic by about 4 dB in CMRR (26.68 dB)
and 2 dB in PSRR+ (26.9 dB). The sibling's figures are over its own grid and
model release, so this is a sanity check, not a calibration.

- **A2** is the cheapest and simplest. It misses 60 dB by 0.4 dB at the worst
  point, and with the optimism seen in row R its CMRR and PSRR+ would be at or
  below 50 dB. No margin on any of the three.
- **B / B2** stack five devices in 1.08 V. The input range is empty over the
  corner and temperature set with either second-stage polarity.
- **C** is the only option that clears all three at the worst point by estimate
  and keeps mid-supply (0.54 V) inside the input range with room on both sides.
  It costs about 30 µA more than A or B.

## Simulation of the selected option

### DC gain, 45 points

`sim/dc-gain/records/20261229-054726-538806b.md`: five corners × −40/27/125 °C ×
1.08/1.20/1.32 V, loop closed at DC with the inverting input at AC ground,
mismatch off.

**Worst: 69.21 dB at ff, 125 °C, 1.08 V**, against the draft 60 dB. Highest:
88.65 dB. Supply current 92–114 µA including the 10 µA reference (draft
≤ 119.7 µA).

### CMRR and PSRR+ with mismatch

`sim/dc-gain/records/mc-20261229-060723-538806b.md`: mismatch Monte Carlo of the
same deck, N = 200, corners tt, ss, ff × three temperatures × three supplies,
**VCM = VDD/2 only**, ideal bias current. Bound = mean + 3σ of the linear ratio.

| Quantity | Worst bound | at | Draft target | Estimate (table above) |
|---|---|---|---|---|
| CMRR | **55.08 dB** | ss, −40 °C, 1.08 V | ≥ 50 dB | 53 dB |
| PSRR+ | **60.00 dB** | ss, −40 °C, 1.08 V | ≥ 50 dB | 55 dB |

The lowest DC gain of any sample is 68.25 dB. This is not a signoff grid: sf and
fs, other input common-mode voltages and layout are not covered, and the bias
current is ideal.

## Do the draft targets hold at 1.2 V?

For the three rows this record is about, **yes, in schematic simulation, on the
grids stated above**: DC gain 69.2 dB against 60, CMRR 55.1 dB against 50 and
PSRR+ 60.0 dB against 50. No target is lowered. This is not evidence for any
other row, and the 70 dB gain stretch is not met at ff, 125 °C.

## Open in the selected circuit

These are findings, not results against a spec row.

- **Cascodes leave saturation, and not only when hot.** M7C is below its model
  Vdsat at every 125 °C point and also at 27 °C at `ff` (−30 mV) and `fs`
  (−13 mV), at all three supplies; its lowest is −146 mV at `ff`, 125 °C. M8C
  is also below Vdsat at every 125 °C point (down to −94 mV at `ff`), and M7 by
  up to 10 mV at `ff`, 125 °C (under 1 mV at `fs`). The record's table names
  only the lowest device per point; the others are in its
  `measurements.json.gz`. Gain stays above 69 dB, but the NMOS cascode bias
  (`MBNC`) needs rework, and M8C's bias needs checking, before any row is
  ratified.
- **Phase margin is 48° to 72°** with the placeholder Cc = 2.5 pF and
  Rz = 3.5 kΩ, below the draft 60° at hot points. Compensation is not designed
  here; the capacitor is DR-0002's subject.
- Noise, slew rate, output range, offset, input range and load drive have not
  been simulated. The input range in the table above is an estimate.
- Sizes are a first pass chosen for DC gain and current.

## Sibling notification

This repo decided first, so a comment on `sg13g2-opamp#332` links this record.
