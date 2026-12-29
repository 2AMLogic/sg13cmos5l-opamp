# 0001: Supply choice and target specification

- **Status**: proposed
- **Date**: 2026-12-28
- **Issue**: #1
- **Carries**: [`spec/target-spec.md`](../target-spec.md)
- **Reviews needed**: this record sets spec rows and bounds, so it needs an EE
  review and a market review, then operator ratification.

## 1. Context

The README held a 15-row draft. Offset, input range, output range and area were
open, and several bounds were copied from the sibling's results. The PDK smoke
run and the input-pair study inform the tooling and device selection. A sized
amplifier, full-grid bench results and layout signoff are still needed. The
targets are set before whole-amplifier measurements.

## 2. Supply: 1.2 V first

Choices considered: 1.2 V only, 3.3 V only, 1.2 V first with 3.3 V later.
**Proposed: 1.2 V first.** Only the 1.2 V version is in scope; 3.3 V is not
promised.

| | 1.2 V (`sg13_lv_*`) | 3.3 V (`sg13_hv_*`) |
|---|---|---|
| Potential users | Feedback and buffer circuits in the core-voltage domain driving on-chip capacitance. A 1.2 V bandgap, which the bandgap repo lists only as a [stretch](https://github.com/2AMLogic/sg13cmos5l-bandgap/blob/8eb0227795c5c33d5b3d1b174757968b6b037618/README.md) | Circuits on the I/O rail, like the existing bandgap core (3.3 V HV) and regulator |
| Named consumer today | **None** | None for this block: the [regulator core](https://github.com/2AMLogic/sg13g2-ldo/blob/300cf6612be73f5ca95165cdaf3dfd8053eab4c3/design/sg13cmos5l/netlist/ldo_core_cmos5l.spice) already has its own error amplifier on `VIN`, driving a `sg13_hv_pmos` gate |
| Constraints | Little headroom: cascodes are hard at 1.08 V and −40 °C, and the input range is narrow. 60 dB is unproven | More headroom ([gf180-opamp](https://github.com/2AMLogic/gf180-opamp/blob/e17c477f9a12bc06ed040a8fe4008d5403d6e405/spec/target-spec.md) sets 60 dB at 3.3 V). Longer minimum channels, different models, a separate design and layout |
| Reuse of evidence | Same LV models as the SG13G2 sibling's studies | Little |

The proposed 1.2 V rail serves the core-voltage use in §3 and lets #4 build on
the sibling's LV device studies. The sibling's 37.8 dB gain bound shows why
the 60 dB target needs evidence from the chosen topology. The bandgap and
regulator already have amplifiers on their 3.3 V rail. A 3.3 V version would
need its own consumer requirements and design. Demand for this 1.2 V version
is still unverified.

## 3. Intended use and what follows from it

The assumed use is an on-chip buffer or feedback amplifier with closed-loop
gain up to about 10 on a 1.2 V supply. It drives 2 pF with no resistive load and
uses an external 10 µA reference. The input common mode stays within 0.1 V of
mid-supply and the output stays at least 0.2 V from either rail.

The design objective for a 0.2 V unity-gain step is to settle within 0.1 % of
the final value in 500 ns. It informs the GBW and open-loop slew targets and is
reported for the unity-gain step. With the single-pole estimate below, a 5 MHz
amplifier at noise gain 10 has a 318 ns time constant and needs about 2.2 µs
to settle to 0.1 % before allowing for slewing.

| Row | Derivation |
|---|---|
| Gain ≥ 60 dB | Static gain error ≈ noise gain / A: 0.1 % at unity gain, 1 % at gain 10. Over a 1 V output excursion at unity gain that is 1 mV |
| CMRR ≥ 50 dB | 3.2 mV/V referred to the input: ≤ 0.63 mV over the 0.2 V common-mode window |
| PSRR+ ≥ 50 dB | A local input-referred supply sensitivity of at most 3.2 mV/V at each tested bias. The 0.24 V span gives a budget estimate of about 0.76 mV if the same sensitivity limit holds throughout at fixed input and output biases |
| Offset, systematic ≤ 1 mV | Same order as the three errors above, so no one of them dominates by design |
| GBW ≥ 5 MHz | Unity-gain linear time constant 32 ns; 6.9 time constants (0.1 %) is 220 ns |
| Slew ≥ 5 V/µs | 40 ns for a 0.2 V step; with the line above, about 260 ns, inside 500 ns with room for slower settling near the edges of the range |
| Phase margin ≥ 60° | Little ringing in the unity-gain step; same figure as the sibling blocks |
| Noise ≤ 100 µVrms | The largest sine inside the ±0.1 V input window, 0.2 Vpp (70.7 mVrms), then has about 57 dB signal-to-noise over 100 Hz–1 MHz, referred to the input; feedback-network noise is not included |
| Input range `VDD`/2 ± 0.1 V | The window assumed above. Row 11 qualifies it by sweeping common mode at fixed output bias |
| Output 0.2 V to `VDD` − 0.2 V | The window assumed above; also the output window of the public 1.2 V gain test condition in §4 |

Row 10 grades the local AC ratio at the three grid supplies. A bound on the
end-to-end offset change would require evidence for the sensitivity between
grid points under the stated fixed-bias conditions.

## 4. Public part data

Fetched from the manufacturers on 2026-12-28. "min" is the datasheet's
guaranteed column; "typ" is not guaranteed. None of these parts is an on-chip
macro, none is specified into 2 pF only, and only two cover 1.2 V or below.

| Part (datasheet) | Conditions | Gain | CMRR | PSRR | Offset, max | Supply current | GBW / slew (typ) |
|---|---|---|---|---|---|---|---|
| [LMV321](https://www.ti.com/lit/ds/symlink/lmv321.pdf) (SLOS263Y) | 2.7 V and 5 V, 25 °C | 83.5 dB min (15 V/mV, 5 V, 2 kΩ) | 50 dB min, 63 typ (2.7 V, VCM 0–1.7 V) | 50 dB min, 60 typ (2.7–5 V) | 7 mV | 170 µA max (2.7 V) | 1 MHz (CL 200 pF) / 1 V/µs |
| [TLV9001](https://www.ti.com/lit/ds/symlink/tlv9001.pdf) (SBOS833R) | 1.8–5.5 V | 104 dB min (5.5 V, 10 kΩ) | 63 dB min, 77 typ (5.5 V, full range, −40–125 °C) | 80 dB min, 105 typ | 1.6 mV (5 V, 25 °C) | 85 µA max over temperature (5.5 V) | 1 MHz / 2 V/µs (5 V) |
| [TLV9041](https://www.ti.com/lit/ds/symlink/tlv9041.pdf) (SBOS836H) | 1.2–5.5 V | 98 dB typ (1.2 V, 10 kΩ, output 0.2 V from rails) | 60 dB min, 77 typ (1.2 V, V− < VCM < 0.5 V, −40–125 °C). Full input range: 60 dB typ, no min | 80 dB min (±0.6 to ±2.75 V) | 2.25 mV (25 °C) | 13 µA max (5.5 V, 25 °C, standard variants) | 350 kHz / 0.2 V/µs (5.5 V for slew) |
| [NCS2001](https://www.onsemi.com/pdf/datasheet/ncs2001-d.pdf) (Rev. 20) | ±2.5 V table (part runs from 0.9 V), 25 °C | 10 kΩ: 86 dB min, 92 typ (20 / 40 kV/V). 2 kΩ: 83.5 dB min, 92 typ (15 / 40 kV/V) | 60 dB min, 70 typ | 55 dB min, 65 typ | 6 mV | not compared | 1.4 MHz / not compared |

The TLV9041 figures come from §6.7 of SBOS836H. Its 98 dB typical large-signal
gain is measured into 10 kΩ over the stated output window. Row 12 specifies
at least 54 dB of incremental gain at each output bias in the window with a
2 pF load and no resistive load.

**Gain, CMRR, PSRR+: keep the draft 60 / 50 / 50 dB as limits.**

- Gain: 60 dB is **23 to 44 dB below** the guaranteed figures of the parts that
  state one. It is kept because §3 needs no more with a capacitive load, the
  parts drive resistive loads and use more stages, and nothing shows that more
  is reachable at 1.2 V here. 70 dB is the stretch.
- CMRR: 50 dB equals LMV321's minimum and is 10 to 13 dB below the minima of
  the other three. TLV9041's minimum applies only below 0.5 V common mode at a
  1.2 V supply; over row 11's 0.50–0.70 V window it is not a guaranteed
  comparison (60 dB typical, no minimum, for the full range).
  The LMV321 figure is at 2.7 V and 25 °C; ours must hold over supply,
  temperature, corners and mismatch.
- PSRR+: 50 dB equals LMV321's minimum (measured by moving the supply from 2.7
  to 5 V) and is 5 to 30 dB below the others.
- [gf180-opamp](https://github.com/2AMLogic/gf180-opamp/blob/e17c477f9a12bc06ed040a8fe4008d5403d6e405/spec/target-spec.md)
  has a 60 dB gain target at 3.3 V. At 1.8 V,
  [sky130-opamp DR-003](https://github.com/2AMLogic/sky130-opamp/blob/29f45cb18d762f447667613f4071e363fcca6bef/spec/decision-records/DR-003-target-spec-ratification.md)
  ratifies 60 dB gain. Its
  [50 dB CMRR target](https://github.com/2AMLogic/sky130-opamp/blob/29f45cb18d762f447667613f4071e363fcca6bef/spec/target-spec.md)
  remains proposed.

**This block should not be offered as comparable to packaged parts on gain or
rejection.**

**Offset 7 mV** takes the loosest guaranteed maximum in the table (LMV321),
applied as a 3σ statistic over temperature and corners. The stretch is
TLV9041's 2.25 mV. The sibling's simulated 46.7 mV is not used.

**Current.** Pending a consumer power budget, we propose 120 µA, including the
10 µA reference branch, for 144 µW at 1.2 V. This is an engineering judgement
between the TLV9001 maximum of 85 µA at 5.5 V and the LMV321 maximum of 170 µA
at 2.7 V. The 85 µA figure sets the stretch goal.

**GBW and slew.** The table gives typical packaged-part figures under vendor
test conditions. For example, the TLV9041 slew figure uses a 10 pF load and
unity feedback at 5.5 V. Row 6 grades the slower edge under open-loop drive
into 2 pF.

## 5. Changes from the README draft

| Row | Draft | Proposed | Why |
|---|---|---|---|
| GBW | ≥ 4.74 MHz | ≥ 5 MHz | The draft was the sibling's measured worst case. Now from §3 (tighter) |
| Slew | ≥ 7.51 V/µs | ≥ 5 V/µs | Same. **This is looser than the draft**; §3 is the only support |
| Noise | ≤ 108.9 µVrms | ≤ 100 µVrms | Same (tighter) |
| Current | ≤ 119.7 µA | ≤ 120 µA | The draft copied the sibling's result. The proposed budget is 0.3 µA higher and includes the 10 µA reference. Its basis is the part comparison in §4 |
| Offset | OPEN | ≤ 1 mV systematic; \|mean\| + 3σ ≤ 7 mV | §3, §4 |
| Input range | OPEN | `VDD`/2 ± 0.1 V | §3 |
| Output range | OPEN | 0.2 V to `VDD` − 0.2 V | §3 |
| Area | OPEN | OPEN | No floorplan, capacitor or device size |
| Capacitor sweep | "stated sweep" | ±20 % minimum (metal-metal); MOS capacitor OPEN | A floor until #3 sets the range. MOS capacitors have no skew corners |

GBW, slew and noise now follow from the assumed use in §3. The sibling's
history is the reason for literal limits with a separate design target: its
[DR-0009](https://github.com/2AMLogic/sg13g2-opamp/blob/66fbeebc1f424e7330f913ee222bc137a0458571/spec/decision-records/0009-literal-limits-design-margin-direction.md)
records four bounds that fail by a rounding error. Its revisions are distinct:
the [ratified table](https://github.com/2AMLogic/sg13g2-opamp/blob/66fbeebc1f424e7330f913ee222bc137a0458571/spec/target-spec.md)
binds 37.8 dB gain, 26.68 dB CMRR and 1.87 dB PSRR+; the 26.9 dB PSRR+ figure in
[sg13g2-opamp#332](https://github.com/2AMLogic/sg13g2-opamp/issues/332) is
later; its new topology does not exist yet.

The design reserves are engineering judgement. They include 3 dB on gain
and rejection, 5° on phase margin and 0.5 mV of the 1 mV systematic offset
budget.

## 6. What changes for issues #4–#6

The rail, device flavour, load and 60 / 50 / 50 dB figures are unchanged.

- **#4 (topology)**: estimate against a required input range of `VDD`/2 ± 0.1 V
  (0.44 V at the low end) and output 0.2 V to `VDD` − 0.2 V; slew 5 V/µs, GBW
  5 MHz, noise 100 µVrms, 120 µA including a 10 µA reference; offset limits.
  Identify operating-region transitions for the row 11 common-mode sweep and
  any resistors whose mismatch can affect offset or CMRR. Check whether the
  input pair steers fully in both directions with row 6's open-loop drive. At
  `VDD` = 1.08 V the individual inputs reach 0.24 V and 0.84 V while their
  common mode stays at 0.54 V.
- **#5 (offset)**: use the input-pair characterization to choose device sizes.
  The whole-amplifier budgets are 1 mV systematic and 7 mV for \|mean\| + 3σ,
  with N ≥ 300 at each required bias. Whole-amplifier offset and CMRR use
  paired draws through the row 11 sweep.
- **#6 (compensation)**: phase margin limit 60°, schematic design target 65°;
  GBW 5 MHz and slew 5 V/µs replace 4.74 and 7.51; metal-metal capacitor
  sweep at least ±20 % (MOS capacitor sweep open until #3 supplies it); three resistor corners.

## 7. Risks

- Rows 3, 9, 10 and 11 may not be met together at 1.2 V. That is #4's question.
  A failure is reported; it does not move a limit without a new record.
- The intended use is an assumption. A real consumer may need something else.
- Offset is set before the device mismatch study. #5 may show that it needs an
  input pair too large for the speed rows.
