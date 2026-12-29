#!/usr/bin/env python3
"""Run the DC gain bench over 45 points and write its record.

    cd sim
    python3 dc-gain/bench.py       # (re)write the fragment from design/netlist
    python3 dc-gain/run.py         # simulate and write records/<id>.md

One ``klt sim`` request per temperature (five corners; all three supplies are
in the one deck), through the harness fleet module.
"""

import datetime as dt
import gzip
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import bench  # noqa: E402
from harness import fleet, testbench  # noqa: E402
from harness.corners import build_grid, resolve_corners  # noqa: E402
from harness.pdk import find_pdk  # noqa: E402

TARGET_DB = 60.0


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def point(m: dict, s: str) -> dict:
    a = [complex(m[f"re_{s}_{k:03d}"], m[f"im_{s}_{k:03d}"]) for k in range(bench.NPOINTS)]
    k = next(k for k in range(bench.NPOINTS - 1) if abs(a[k]) >= 1 > abs(a[k + 1]))
    # Interpolate the unity crossing in log magnitude.
    t = math.log(abs(a[k])) / math.log(abs(a[k]) / abs(a[k + 1]))
    phase = [math.degrees(math.atan2(z.imag, z.real)) for z in (a[k], a[k + 1])]
    if phase[1] - phase[0] > 180:
        phase[1] -= 360
    if phase[0] - phase[1] > 180:
        phase[1] += 360
    low = {d: abs(m[f"vds_{s}_{d}"]) - abs(m[f"vdss_{s}_{d}"]) for d in bench.DEVICES}
    worst = min(low, key=low.get)
    return {
        "a0": 20 * math.log10(abs(a[10])),
        "a0_01": 20 * math.log10(abs(a[0])),
        "gbw": bench.F_START * 10 ** ((k + t) / bench.PER_DECADE) / 1e6,
        "pm": 180 + phase[0] + t * (phase[1] - phase[0]),
        "idd": (bench.IBIAS + sum(abs(m[f"ids_{s}_{d}"]) for d in bench.FROM_VDD)) * 1e6,
        "cmrr": 20 * math.log10(abs(a[10]) / m[f"ac_{s}"]),
        "psrr": 20 * math.log10(abs(a[10]) / m[f"av_{s}"]),
        "margin_dev": worst, "margin_mv": low[worst] * 1e3,
    }


def main() -> None:
    frozen = (HERE / "testbench" / "dcgain.spice").read_text()
    if frozen != "\n".join(bench.fragment()) + "\n":
        raise SystemExit("testbench is stale: run bench.py")
    if git("status", "--porcelain", "--", str(HERE / "testbench"), str(HERE / "bench.py"),
           str(bench.NETLIST)):
        raise SystemExit("commit the bench and netlist first")
    tb = testbench.load(HERE / "testbench")
    pdk = find_pdk(HERE.parent)
    pdk.check_osdi()
    commit = git("rev-parse", "--short", "HEAD")
    record_id = f"{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}-{commit}"
    out = HERE / "corners" / record_id
    work = HERE / "_build" / record_id
    points = build_grid(resolve_corners(tb.corners), tb.temperatures_c, [1.2])
    results = fleet.run_grid(tb, pdk, points, work)
    failed = [f"{r.point.corner.name}@{r.point.temp_c:g}: {r.message}"
              for r in results if r.status != "ok"]
    if failed:
        raise SystemExit("\n".join(failed))
    out.mkdir(parents=True)
    raw = {f"{r.point.corner.name}@{r.point.temp_c:g}": r.measurements for r in results}
    (out / "measurements.json.gz").write_bytes(
        gzip.compress(json.dumps(raw, sort_keys=True).encode(), mtime=0))
    jobs = []
    for env in sorted(work.glob("*.envelope.json")):
        data = json.loads(env.read_text())
        jobs.append(((data.get("environment") or {}).get("remote") or {}).get("job_id", "local"))
        header = {k: v for k, v in data.items()
                  if k not in ("corners", "measurements", "coverage")}
        (out / env.name).write_text(json.dumps(header, indent=1) + "\n")

    rows = []
    for r in results:
        for s, vdd in bench.SUPPLIES.items():
            rows.append({"corner": r.point.corner.name, "temp": r.point.temp_c, "vdd": vdd,
                         **point(r.measurements, s)})
    worst = min(rows, key=lambda x: x["a0"])

    def span(key):
        lo, hi = min(rows, key=lambda x: x[key]), max(rows, key=lambda x: x[key])
        return (f"{lo[key]:.2f} ({lo['corner']}, {lo['temp']:g} °C, {lo['vdd']} V) | "
                f"{hi[key]:.2f} ({hi['corner']}, {hi['temp']:g} °C, {hi['vdd']} V)")

    lines = [
        f"# Open-loop DC gain of `opamp_fc`: record {record_id}", "",
        "Characterisation for issue #4. The 60 dB figure is the **draft** target "
        "(README), not a ratified bound.", "",
        "## Result", "",
        f"**Worst DC gain over {len(rows)} points: {worst['a0']:.2f} dB** at "
        f"`{worst['corner']}`, {worst['temp']:g} °C, {worst['vdd']} V, "
        f"{'above' if worst['a0'] >= TARGET_DB else 'BELOW'} the {TARGET_DB:g} dB draft target "
        f"({worst['a0'] - TARGET_DB:+.2f} dB).", "",
        "## Conditions", "",
        "- Schematic (`design/opamp_fc.sch`), no layout parasitics, **mismatch off**.",
        "- 5 MOS corners × −40/27/125 °C × 1.08/1.20/1.32 V. Resistor and capacitor "
        "libraries at typical (the amplifier uses ideal Cc and Rz).",
        "- Loop closed at DC through 1 GH; inverting input returned through 1 F to AC ground. "
        "VCM = VDD/2, CL = 2 pF, no resistive load, 10 µA external bias current.",
        "- DC gain is |Av| at 1 Hz. The same points at 0.1 Hz differ by at most "
        f"{max(abs(x['a0'] - x['a0_01']) for x in rows):.3f} dB.", "",
        "## Range of each quantity", "",
        "| Quantity | lowest | highest |", "|---|---|---|",
        f"| DC gain, dB | {span('a0')} |",
        f"| Unity-gain frequency, MHz | {span('gbw')} |",
        f"| Phase margin, deg | {span('pm')} |",
        f"| Supply current incl. 10 µA reference, µA | {span('idd')} |",
        f"| CMRR at 1 Hz, **mismatch off**, dB | {span('cmrr')} |",
        f"| PSRR+ at 1 Hz, **mismatch off**, dB | {span('psrr')} |",
        f"| Smallest Vds − Vdsat of any signal-path device, mV | {span('margin_mv')} |", "",
        "The CMRR and PSRR+ rows are systematic-only side outputs of one bench; they are not "
        "the mismatch-inclusive statistic and support no rejection claim. Phase margin and "
        "unity-gain frequency use an ideal Cc (2.5 pF) and Rz (3.5 kΩ). A negative "
        "Vds − Vdsat means that device is below its model saturation voltage there "
        "(at VCM = VDD/2, output at VDD/2).", "",
        "## All points", "",
        "| Corner | °C | VDD | gain dB | UGF MHz | PM deg | Idd µA | min Vds−Vdsat mV (device) |",
        "|---|---|---|---|---|---|---|---|",
        *(f"| {x['corner']} | {x['temp']:g} | {x['vdd']} | {x['a0']:.2f} | {x['gbw']:.2f} | "
          f"{x['pm']:.1f} | {x['idd']:.1f} | {x['margin_mv']:.0f} ({x['margin_dev']}) |"
          for x in rows), "",
        "## Provenance", "",
        f"- PDK commit `{pdk.revision}`; repo commit `{commit}`.",
        f"- `design/netlist/opamp_fc.spice` sha256 `{sha(bench.NETLIST)}`",
        f"- `testbench/dcgain.spice` sha256 `{sha(HERE / 'testbench' / 'dcgain.spice')}`",
        f"- `testbench/tb.json` sha256 `{sha(HERE / 'testbench' / 'tb.json')}`",
        f"- klt jobs: {', '.join(f'`{j}`' for j in jobs)}. Staged model files are hashed in "
        f"`corners/{record_id}/*.envelope.json`.",
        f"- Measured values: `corners/{record_id}/measurements.json.gz`.",
    ]
    (HERE / "records").mkdir(exist_ok=True)
    (HERE / "records" / f"{record_id}.md").write_text("\n".join(lines) + "\n")
    print(record_id, worst)


if __name__ == "__main__":
    main()
