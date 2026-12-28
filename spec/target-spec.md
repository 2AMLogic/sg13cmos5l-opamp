# Target specification — sg13cmos5l-opamp

**Status: proposed**

Nothing here is ratified, and nothing here is measured. No bound in this file
comes from a simulation of this block. Reasons, sources and part comparisons are
in [decision record 0001](decision-records/0001-target-specification.md).
Ratification follows [README.md](../README.md#target-specification-proposed)
and `CLAUDE.md`.

## 1. Supply choice

**1.2 V ±10 % first, with `sg13_lv_*` devices only.** A 3.3 V version is not
opened. It needs its own decision record, and no 3.3 V device may be mixed into
this one. This block is not a replacement for the bandgap or regulator
amplifiers, which run from 3.3 V.

## 2. Operating conditions (all rows, unless a row says otherwise)

| Item | Condition |
|---|---|
| Supply `VDD` | 1.08, 1.20, 1.32 V; `VSS` = 0 V |
| Temperature | −40, 27, 125 °C |
| MOS corners | `mos_tt`, `mos_ff`, `mos_ss`, `mos_sf`, `mos_fs` (`cornerMOSlv.lib`). Rows 8b and 9 use the matching `_mismatch` sections (§5) |
| Resistor corners | `res_typ`, `res_bcs`, `res_wcs` (`cornerRES.lib`), crossed with the above whenever a resistor is in the signal or bias path |
| Compensation capacitor | Metal-metal: nominal × {0.8, 1.0, 1.2}, or the wider range issue #3 records. MOS capacitor: **OPEN**. `cornerMOSCAP.lib` has no skew corners, so it defines no sweep (§6) |
| Load | 2 pF from output to `VSS`; no resistive load |
| Bias | External reference current, 10 µA nominal, ideal source. A different value needs a decision record. No on-chip bias generator |
| Input common mode `VCM` | `VDD`/2 unless the row says otherwise |
| Output operating point | `VOUT` = `VDD`/2 unless the row says otherwise |
| AC benches | Loop closed at DC only. For AC the loop is broken with the inverting input at AC ground, except where row 9 drives it (§5) |
| "DC" value | The low-frequency shelf, read at 1 Hz; the bench shows it is flat to within 0.1 dB up to 10 Hz |

The base grid is 45 points (5 × 3 × 3). With resistors it is 135, and with a
three-value metal-metal capacitor sweep 405.

**Extracted recheck.** Every row is rerun on the extracted netlist (with
parasitics) over the same grid, the same statistics and the same limits. No
reduced grid. A schematic pass alone does not meet a row.

## 3. Pass rules

- **Limits are literal.** The raw, unrounded value is compared with the limit as
  written. 59.996 dB fails a 60 dB limit.
- **Corner rows** pass when the worst grid point meets the limit. A point that
  does not converge or has no measurement is a fail.
- **Statistical rows** pass when the stated statistic meets the limit at every
  grid point.
- **Design target** is the value to design to on the schematic, so that layout
  has room. It is not a pass rule: a result between the limit and the design
  target passes, and the record says the reserve was not kept.
- **Stretch** goals are never graded as pass or fail.
- A missing limit is marked **OPEN** and cannot pass.

## 4. Rows

Class: **C** = deterministic corner, **S** = statistical, **P** = physical
signoff. Source tags: **[use]** = derived from intended use in decision record
0001 §3; **[part]** = compared with public part data in §4 there.

| # | Parameter | Binding limit | Design target (schematic) | Stretch | Class | Source |
|---|---|---|---|---|---|---|
| 1 | Supply voltage | All rows met over 1.08–1.32 V | — | 3.3 V version, not opened | C | §1; [use] |
| 2 | Load | All rows met with 2 pF, no resistive load | — | — | C | [use]; same load as the sibling blocks |
| 3 | Open-loop DC gain | ≥ 60 dB | ≥ 63 dB | ≥ 70 dB | C | [use], [part] |
| 4 | Gain-bandwidth (0 dB crossing) | ≥ 5 MHz | ≥ 5.5 MHz | — | C | [use] |
| 5 | Phase margin | ≥ 60° | ≥ 65° | — | C | [use] |
| 6 | Slew rate, slower edge | ≥ 5 V/µs | ≥ 5.5 V/µs | — | C | [use] |
| 7 | Input noise, integrated 100 Hz–1 MHz | ≤ 100 µVrms | ≤ 90 µVrms | — | C | [use] |
| 8a | Input offset, systematic, \|Vos\| with mismatch off | ≤ 1 mV | ≤ 0.5 mV | — | C | [use] |
| 8b | Input offset with mismatch, \|mean\| + 3σ | ≤ 7 mV | ≤ 6.3 mV | ≤ 2.25 mV | S | [part] |
| 9 | CMRR, DC, mismatch included, 3σ | ≥ 50 dB | ≥ 53 dB | ≥ 60 dB | S | [use], [part] |
| 10 | PSRR+, DC | ≥ 50 dB | ≥ 53 dB | ≥ 60 dB | C | [use], [part] |
| 11 | Input common-mode range | Contains `VDD`/2 ± 0.1 V | — | 0.2 V to `VDD` − 0.4 V | C (+S) | [use] |
| 12 | Output voltage range | Incremental open-loop gain ≥ 54 dB throughout 0.2 V to `VDD` − 0.2 V | Incremental gain ≥ 57 dB at the ends | 0.1 V to `VDD` − 0.1 V | C | [use], [part] |
| 13 | Supply current, reference included | ≤ 120 µA | ≤ 108 µA | ≤ 85 µA | C | [part] |
| 14 | Area | **OPEN** | — | — | P | see §6 |
| 15 | Signoff | DRC clean, LVS match, rows 1–13 met on the extracted netlist | — | — | P | practice of the sibling blocks |

### Intervals

| `VDD` | Input common mode, required (row 11) | Output voltage, required (row 12) |
|---|---|---|
| 1.08 V | 0.44 to 0.64 V | 0.20 to 0.88 V |
| 1.20 V | 0.50 to 0.70 V | 0.20 to 1.00 V |
| 1.32 V | 0.56 to 0.76 V | 0.20 to 1.12 V |

The row 11 interval contains every common-mode bias point, including both ends
of the unity-gain step. The open-loop slew test holds common mode at `VDD`/2
while the individual inputs swing outside that interval.

## 5. Test conditions and evidence per row

| # | Measurement |
|---|---|
| 1, 2 | No bench of their own. Met when rows 3–13 are met on the grid of §2 |
| 3 | AC, differential gain at the DC shelf |
| 4, 5 | AC, loop gain into 2 pF; frequency and phase margin where the gain is 0 dB |
| 6 | Unity-gain step between `VDD`/2 − 0.1 V and `VDD`/2 + 0.1 V, with an input edge of 1 ns; and an open-loop drive of ±0.3 V per input in antiphase. The graded figure is from the overdriven drive: output slope between 30 % and 70 % of `VDD`, worse of the two edges. The unity-gain step is reported (overshoot and settling to 0.1 %), not graded |
| 7 | Noise analysis, input-referred, integrated 100 Hz–1 MHz; spot values at 100 Hz, 1 kHz, 1 MHz reported |
| 8a | DC, unity feedback, mismatch off, at `VCM` = the low end, middle and high end of row 11 |
| 8b | Monte Carlo, mismatch on. Both are required: the `mos_tt_mismatch`, `mos_ff_mismatch`, `mos_ss_mismatch`, `mos_sf_mismatch` or `mos_fs_mismatch` section matching the grid corner, **and** `mm_ok=1` on every transistor, on the schematic and on the extracted netlist. The deterministic sections accept `mm_ok` but do not vary devices (PDK `f7bca32`). Before grading, a mismatch-sensitive control with the same setup shows nonzero spread; zero σ at any grid point is a fail. N ≥ 300 per grid point and `VCM` of 8a, fixed recorded seed. Mean and sample σ of Vos; also report the count of samples with \|Vos\| > 7 mV and the 95 % confidence interval on σ. The statistic stands for a two-sided 99.73 % yield **if** Vos is normal; the record reports whether it is |
| 9 | Same Monte Carlo draw as 8b, with the same sections, flag and nonzero-spread control. Both AC gains of a sample are taken at one DC operating point with the same device parameters (no redraw between them). Adm: differential drive, +0.5 V AC on the non-inverting input and −0.5 V on the inverting input. Acm: 1 V AC, equal and in phase, on both inputs. Per sample, r = \|Acm/Adm\| (linear). CMRR₃σ = −20·log10(mean(r) + 3·σ(r)), computed in linear units, never by averaging dB. Also report the mismatch-off value (deterministic sections) and the worst sample |
| 10 | AC on `VDD`, mismatch off; Adm/Avdd at the DC shelf. The reference source is ideal, so this excludes the reference's own supply sensitivity. PSRR− is not specified (§6) |
| 11 | Rows 3, 8a, 8b and 9 met at all three `VCM` points (low, middle, high). The window qualifies DC performance. Rows 4–6 use mid-supply bias, so phase margin at the window edges is ungraded |
| 12 | DC sweep of `VOUT` with `VCM` = `VDD`/2: incremental open-loop gain ≥ 54 dB at every point from 0.2 V to `VDD` − 0.2 V (half of row 3, so the static gain error at most doubles at the ends) |
| 13 | DC current from `VDD`, including the 10 µA reference branch, at the operating point of §2 |
| 14 | OPEN |
| 15 | `klt drc --deck sg13cmos5l` report, `klt lvs` match report and `klt extract` netlist, all committed, plus the extracted reruns |

Each result is an append-only record naming the netlist, PDK commit, tool
versions and seeds.

## 6. Open items

| Item | Missing evidence |
|---|---|
| Area (row 14) | A capacitor choice with its area per pF (#3), the input-pair gate area from the offset study (#5), a topology (#4), and a floorplan |
| MOS capacitor sweep | Only if #3 picks a MOS capacitor. #3's bias-dependent statistical characterization must supply the spread, and a decision record must set how it enters the schematic and extracted grids. Until then, rows that depend on the capacitor cannot pass with a MOS capacitor |
| PSRR− | No intended use has set a figure: the supply here is one rail against ground. Needs a consumer with a ground-noise requirement |
| AC CMRR and PSRR | No consumer bandwidth requirement. Reported at 1 kHz, 100 kHz and 1 MHz, not graded |
| Input capacitance | #5's gate-area table. Reported, not graded |
| Feasibility of rows 3, 9, 10, 11 | #4. A row that cannot be met is reported with numbers; changing it needs a new decision record |
| Reference current tolerance | No bias source exists. Benches use 10 µA ideal |
