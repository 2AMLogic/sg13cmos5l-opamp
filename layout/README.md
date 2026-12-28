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
