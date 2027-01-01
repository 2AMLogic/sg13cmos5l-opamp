# DR-0004: NMOS cascode bias

Status: proposed

Issue #34 follows up the headroom finding in
[DR-0003](0003-amplifier-topology.md#open-in-the-selected-circuit).
This circuit decision leaves specification ratification to #1.

## Design target set before verification

Require **at least +10 mV** on **each of M7, M7C, M8 and M8C** at every
mismatch-off point. Compute the margin in mV as
`1000 × (abs(vds) − abs(vdss))` using the PSP operating point and compare
before rounding. Zero is the model boundary. A 10 mV reserve allows a
10 mV loss in this difference before reaching that boundary, about 5% of
M7's hot saturation voltage in the original design. This is a modest
schematic design allowance at mid-supply. It gives no guarantee for signal
swing, random mismatch or layout parasitics.

Use the [original gain run](../../sim/dc-gain/records/20261229-054726-538806b.md)
as the reference for all 45 points, with the same load, loop and reference
current. Check the draft 60 dB gain target independently and repeat the
[paired rejection check](../../sim/dc-gain/records/mc-20261231-114329-8f62063.md)
on the new circuit.

## Headroom budget

At ff, 125 °C and 1.08 V, the original operating point gives M7 and M7C
187 and 35 mV of Vds. Their model saturation voltages are 197 and 180 mV.
The two devices share just 222 mV because n1 also sets the mirror gate
voltage. On the other side, M9 sets o1 at about 298 mV for a stack that
needs 197 + 167 mV even before the reserve. Moving c7 and c8 by adjusting
MBNC alone would redistribute each stack's voltage. Both stacks need
more total headroom or lower saturation voltages.
