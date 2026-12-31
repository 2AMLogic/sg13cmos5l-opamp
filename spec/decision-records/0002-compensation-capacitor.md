# 0002: compensation capacitor is `cap_cmomi`

Status: RATIFIED (2026-12-29). Reviews at head `38499811`: [EE, approve](https://github.com/2AMLogic/sg13cmos5l-opamp/pull/10#issuecomment-8172732850); [market, not-applicable](https://github.com/2AMLogic/sg13cmos5l-opamp/pull/10#issuecomment-8172733624).

Issue: #3. Classification: process record (chooses a device; changes no spec row
or bound).

## Decision

Compensation capacitors in this block are **`cap_cmomi`** (metal-oxide-metal,
Metal1 to Metal4, `mmin=1 mmax=4 feed=double`).

- **Orientation:** `PLUS` on the high-impedance (first-stage) node, `MINUS` on
  the output.
- **Value sweep:** every bench whose result depends on the capacitor runs it at
  **0.80, 1.00 and 1.20 times** the model value. This is an engineering
  assumption: the PDK has no spread for this device.
- **LVS:** the capacitor's size is **not verified** by `klt lvs` today (see
  below). A layout sign-off has to check the drawn size another way, and say how.

## Evidence

[Bench record 20261228-235155-af0a1f3](../../sim/compcap/records/20261228-235155-af0a1f3.md)
and [`layout/README.md`](../../layout/README.md#compensation-capacitors-issue-3).
All electrical figures are model results at the pinned PDK commit, not silicon.

| | `cap_cmomi` | `cap_cmomf` | `moscap_p` | `moscap_n` |
|---|---|---|---|---|
| C over +-1.32 V, -40 to 125 C (fF) | 1002, constant | 1002, constant | 177 to 1036 | 125 to 1043 |
| um2 per pF | 988 (drawn) | 791 (drawn) | 78 to 457 (gate only) | 78 to 647 (gate only) |
| Between two signal nodes | yes | yes | yes | **no** |
| Substrate path in model | 27 fF on `MINUS` | none | none | none |
| Series loss in model | 0.41 ohm | none | gate only | gate only |
| Process spread in model | none | none | statistical only | statistical only |
| Drawable from the cmos5l PCell library | yes | yes | no | no |
| `klt lvs` | topology only | match, with size | no device class | no device class |

## Why

**Not MOS.** A Miller capacitor sits between the first-stage output and the
output, and the output is meant to move over a wide range. Both MOS types lose
most of their capacitance inside that range (`moscap_p` to about 1/6), so the
compensation would change with output voltage. `moscap_n` also has one plate on
the substrate and cannot be placed there at all. Neither MOS type can be drawn
from the cmos5l PCell library at the pinned commit, and `klt` cannot recognise
them ([klayout-tools#11792](https://github.com/2AMLogic/klayout-tools/issues/11792)).
Their area advantage (up to about 12x at the best bias, much less at the worst)
does not outweigh this for a capacitor of a few pF. Series or anti-parallel MOS
combinations were not studied.

**`cap_cmomi` over `cap_cmomf`.** This is the closer call. `cap_cmomf` is about
20 % smaller and its size does verify in LVS. `cap_cmomi` is chosen because its
model carries a substrate path and series resistance, so a schematic simulation
shows which node is loaded. `cap_cmomf` has neither: every bench would simulate
it as ideal and need the parasitic added by hand. `cap_cmomf`'s PDK model is
also labelled low-frequency only.

## What is not known

- **The value itself.** Coefficients are transferred from SG13G2 and unvalidated
  on this process. The +-20 % range rests on the PDK's interconnect extraction
  corners (about -9 % / +15 % on sidewall capacitance) plus margin.
- **The substrate parasitic.** The model says 27 fF on `MINUS` and nothing on
  `PLUS`. A solid Metal1 plate estimate allows up to about 40 fF over both
  terminals. `klt extract --parasitics` reports about 320 fF on each, but it
  ignores finger-to-finger shielding
  ([klayout-tools#11830](https://github.com/2AMLogic/klayout-tools/issues/11830)),
  so it is an upper bound. It does not resolve which terminal is larger; the
  orientation rule rests on the model and the PCell's feed, and post-layout
  extraction has to confirm it.
- **LVS size.** The extracted `W`/`L` come from the recognition marker (30.9 x
  32.04 um for a 30.5 x 30.5 um device), so a full compare reports a mismatch.
  With size excluded the compare matches on topology only
  ([klayout-tools#11832](https://github.com/2AMLogic/klayout-tools/issues/11832)).

## Revisit if

- silicon or a PDK update gives `cap_cmomi` a measured value or spread;
- the size cannot be checked at layout sign-off, which would favour `cap_cmomf`;
- the capacitor needed is large enough that about 1000 um2 per pF dominates the
  block area.
