#!/usr/bin/env python3
"""Mismatch Monte Carlo of CMRR and PSRR+ on the DC gain bench.

    cd sim && python3 dc-gain/mc.py     # simulate and write records/mc-<id>.md

Same deck as bench.py (every amplifier device carries mm_ok=1), run with the
``mos_*_mismatch`` sections. The DC loop nulls each sample's offset. The
statistic is mean + 3 sample standard deviations of the linear magnitudes
|Acm/Ad| and |Avdd/Ad|, converted to rejection in dB. The SG13G2 sibling's
DR-0004 instead uses linear Acm and a fixed differential gain per grid point.
"""

import dataclasses
import datetime as dt
import gzip
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import bench  # noqa: E402
import run  # noqa: E402
from harness import fleet, testbench  # noqa: E402
from harness.corners import CORNERS, PvtPoint, register_corner  # noqa: E402
from harness.pdk import find_pdk  # noqa: E402

N, SEED = 200, 20261229
TEMPS = (-40.0, 27.0, 125.0)
PROCESSES = ("tt", "ss", "ff")
for p in PROCESSES:
    register_corner(f"{p}_mm", ("cap_typ", f"mos_{p}_mismatch", "res_typ"),
                    f"{p} with per-instance mismatch")
NAMES = [f"a{c}_{s}" for c in "dcv" for s in bench.SUPPLIES]


def bound_db(ratios: list[float]) -> tuple[float, float]:
    """(median, mean + 3 sigma) rejection in dB from |A_unwanted / Ad|."""
    mean = sum(ratios) / len(ratios)
    sd = math.sqrt(sum((r - mean) ** 2 for r in ratios) / (len(ratios) - 1))
    return (-20 * math.log10(sorted(ratios)[len(ratios) // 2]),
            -20 * math.log10(mean + 3 * sd))


def main() -> None:
    tb = testbench.load(HERE / "testbench")
    tb = dataclasses.replace(
        tb, analyses=("ac lin 1 1 1",),
        measure={f"a{c}_{s}": f"mag(v(out_{c}_{s}))" for c in "dcv" for s in bench.SUPPLIES})
    pdk = find_pdk(HERE.parent)
    pdk.check_osdi()
    commit = run.git("rev-parse", "--short", "HEAD")
    record_id = f"mc-{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}-{commit}"
    out = HERE / "corners" / record_id
    data, jobs = {}, []
    for temp in TEMPS:
        points = [PvtPoint(CORNERS[f"{p}_mm"], temp, 1.2, i) for i, p in enumerate(PROCESSES)]
        samples, header = fleet.run_mc(tb, pdk, points, N, SEED, HERE / "_build" / record_id,
                                       out, f"t{temp:g}")
        jobs.append(((header.get("environment") or {}).get("remote") or {}).get("job_id", "local"))
        for name, rows in samples.items():
            data[f"{name[:2]}@{temp:g}"] = rows
    (out / "samples.json.gz").write_bytes(
        gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))

    rows = []
    for key, samples in data.items():
        corner, temp = key.split("@")
        for s, vdd in bench.SUPPLIES.items():
            cm = bound_db([x[f"ac_{s}"] / x[f"ad_{s}"] for x in samples])
            ps = bound_db([x[f"av_{s}"] / x[f"ad_{s}"] for x in samples])
            gain = [20 * math.log10(x[f"ad_{s}"]) for x in samples]
            rows.append((corner, float(temp), vdd, min(gain), *cm, *ps))
    low_gain = min(rows, key=lambda r: r[3])
    low_cm = min(rows, key=lambda r: r[5])
    low_ps = min(rows, key=lambda r: r[7])

    def where(r):
        return f"{r[0]}, {r[1]:g} °C, {r[2]} V"

    lines = [
        f"# CMRR and PSRR+ of `opamp_fc` with mismatch: record {record_id}", "",
        "Characterisation for issue #4: a check on the topology record's estimates. The 50 dB "
        "figures are **draft** targets. Not a signoff grid: corners tt, ss, ff only, "
        f"N = {N}, VCM = VDD/2 only, ideal Cc, Rz and bias current.", "",
        "## Result", "",
        f"- CMRR, mean + 3σ bound, worst of {len(rows)} points: **{low_cm[5]:.2f} dB** "
        f"({where(low_cm)}).",
        f"- PSRR+, mean + 3σ bound, worst: **{low_ps[7]:.2f} dB** ({where(low_ps)}).",
        f"- Lowest DC gain of any sample: {low_gain[3]:.2f} dB ({where(low_gain)}).", "",
        "## Conditions", "",
        "Deck of `testbench/dcgain.spice`, 1 Hz AC. `mos_*_mismatch` sections, typical "
        f"resistor and capacitor libraries, seed {SEED}, mismatch data from the pinned PDK's "
        "`sg13g2_moslv_mismatch.lib`. Bound = −20·log10(mean + 3·sd) of the per-sample "
        "magnitude ratio |Acm/Ad| or |Avdd/Ad|. This folds the distribution before "
        "computing the sample standard deviation. It gives no yield estimate.", "",
        "| Corner | °C | VDD | min gain dB | CMRR median dB | CMRR bound dB | PSRR+ median dB "
        "| PSRR+ bound dB |", "|---|---|---|---|---|---|---|---|",
        *(f"| {r[0]} | {r[1]:g} | {r[2]} | " + " | ".join(f"{v:.2f}" for v in r[3:]) + " |"
          for r in rows), "",
        "## Provenance", "",
        f"- PDK commit `{pdk.revision}`; repo commit `{commit}`.",
        f"- `testbench/dcgain.spice` sha256 `{run.sha(HERE / 'testbench' / 'dcgain.spice')}`",
        f"- klt jobs: {', '.join(f'`{j}`' for j in jobs)}.",
        f"- Samples, requests and envelope headers: `corners/{record_id}/`.",
    ]
    (HERE / "records").mkdir(exist_ok=True)
    (HERE / "records" / f"{record_id}.md").write_text("\n".join(lines) + "\n")
    print(record_id, low_cm[5], low_ps[7])


if __name__ == "__main__":
    main()
