# layout

Physical verification (DRC/LVS) and its tooling. Where the artifacts land is decided by the flow this repo adopts.

## Trivial-cell DRC (toolchain bring-up)

`trivial-cell/make.py` writes a single Metal1 square. With `klt` at the commit
in `toolchain.json`, from the repo root:

```bash
uv run --no-project --with klayout==0.30.14 python layout/trivial-cell/make.py
klt drc --deck sg13cmos5l --backend local --portable-paths --format json \
  -o layout/trivial-cell/drc-a14b44f11295.json layout/trivial-cell/trivial.gds
```

Result at `a14b44f112950352b0c3ee8b27615917e21b952c`: `clean`, 0 violations
(`drc-a14b44f11295.json`). Only `metal1.width.1` and `metal1.space.1` were
exercised, since only Metal1 is drawn. This shows the tool runs, nothing about
design layout.

## Compensation capacitors (issue #3)

`compcap/make.py` draws one `cap_cmomi` and one `cap_cmomf` of about 1 pF from
the PDK's own PCells and labels the two terminals. MOS capacitors cannot be
drawn: at the pinned PDK commit the cmos5l library does not register
`moscap_n` / `moscap_p` and has no parameters for them.

With `klt` at the commit in `toolchain.json`, in `layout/compcap/`, for
`C` in `cap_cmomi`, `cap_cmomf`:

```bash
klt drc --deck sg13cmos5l --backend local --portable-paths --format json -o drc-$C.json $C.gds
klt extract --deck sg13cmos5l --backend local --format json -o extract-$C.cir $C.gds > extract-$C.json
klt extract --deck sg13cmos5l --backend local --parasitics --format json -o parasitics-$C.cir $C.gds > parasitics-$C.json
klt lvs --backend local --format json lvs-$C.request.json > lvs-$C.json
```

| Check | `cap_cmomi` (chosen type) | `cap_cmomf` |
|---|---|---|
| DRC (`sg13cmos5l` curated deck) | clean, 0 violations | clean, 0 violations |
| Extract | 1 device, `W=30.9U L=32.04U` (drawn 30.5 / 30.5) | 1 device, `W=27.9U L=27.9U` (as drawn) |
| Extract `--parasitics` | 327 / 318 fF to substrate, unshielded upper bound | 283 / 283 fF, same caveat |
| LVS, all parameters | **mismatch**: `w_um`, `l_um` (`lvs-cap_cmomi.json`) | match (`lvs-cap_cmomf.json`) |
| LVS, size excluded (`compare_parameters: []`) | match: topology and class only (`lvs-cap_cmomi-topology.json`) | not run |
| Negative control | both plates on one net: mismatch (`lvs-cap_cmomi-short.json`) | wrong `W`: mismatch (`lvs-cap_cmomf-wrong-w.json`) |

**`cap_cmomi` size is not verified by LVS.** The extractor reads `W`/`L` from
the recognition marker, which the PCell draws around the feed. The PDK's own
deck does not compare them; `klt` does
([klayout-tools#11832](https://github.com/2AMLogic/klayout-tools/issues/11832)).
Do not copy the extracted `W`/`L` into a schematic: the model would return a
larger capacitance than the one drawn.

Other tool gaps: parasitics over the device's own finger metal
([#11830](https://github.com/2AMLogic/klayout-tools/issues/11830)), no
MOS-capacitor device class
([#11792](https://github.com/2AMLogic/klayout-tools/issues/11792)), PDK PCells
not loadable through `klt gen`
([#11790](https://github.com/2AMLogic/klayout-tools/issues/11790)).
