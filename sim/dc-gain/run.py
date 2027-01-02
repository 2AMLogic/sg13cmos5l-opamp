#!/usr/bin/env python3
"""Run the DC gain bench over 45 points and write its record.

    cd sim
    python3 dc-gain/bench.py       # (re)write the fragment from design/netlist
    python3 dc-gain/run.py         # simulate and write records/<id>.md

One ``klt sim`` request of 5 corners x 3 temperatures (../onejob.py); all three
supplies are in the one deck.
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
import onejob  # noqa: E402
from harness import testbench  # noqa: E402
from harness.corners import build_grid, resolve_corners  # noqa: E402
from harness.pdk import find_pdk  # noqa: E402

TARGET_DB = 60.0
TARGET_MV = 10.0  # DR-0004, before verification
STACKS = ("m7", "m7c", "m8", "m8c")
BASELINE = "20261229-054726-538806b"
OLD_FROM_VDD = ("m3", "m4", "m10", "mbp", "mbpc", "mb4")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_bench():
    if ((bench.TB / "dcgain.spice").read_text() != "\n".join(bench.fragment()) + "\n"
            or json.loads((bench.TB / "tb.json").read_text()) != bench.manifest()):
        raise SystemExit("testbench is stale: run bench.py")
    inputs = [bench.TB, bench.NETLIST, HERE / "bench.py", HERE / "run.py", HERE / "mc.py",
              HERE.parent / "onejob.py", HERE.parent / "harness"]
    if git("status", "--porcelain", "--", *map(str, inputs)):
        raise SystemExit("commit the bench, harness and netlist first")
    return testbench.load(bench.TB)


def gain_db(m: dict, s: str, k: int = 10) -> float:
    return 20 * math.log10(abs(complex(m[f"re_{s}_{k:03d}"], m[f"im_{s}_{k:03d}"])))


def supply_ua(m: dict, s: str, branches: tuple[str, ...]) -> float:
    return (bench.IBIAS + sum(abs(m[f"ids_{s}_{d}"]) for d in branches)) * 1e6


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
    margins = {d: 1e3 * (abs(m[f"vds_{s}_{d}"]) - abs(m[f"vdss_{s}_{d}"]))
               for d in bench.DEVICES}
    return {
        "a0": gain_db(m, s),
        "a0_01": gain_db(m, s, 0),
        "gbw": bench.F_START * 10 ** ((k + t) / bench.PER_DECADE) / 1e6,
        "pm": 180 + phase[0] + t * (phase[1] - phase[0]),
        "idd": supply_ua(m, s, bench.FROM_VDD),
        "cmrr": 20 * math.log10(abs(a[10]) / m[f"ac_{s}"]),
        "psrr": 20 * math.log10(abs(a[10]) / m[f"av_{s}"]),
        "margins": margins, "margin_mv": min(margins.values()),
    }


def coordinates(row: dict) -> str:
    return f"{row['corner']} | {row['temp']:g} | {row['vdd']:.2f}"


def headroom(rows: list[dict]) -> list[str]:
    lines = [
        "## NMOS stacks", "",
        f"[DR-0004](../../../spec/decision-records/0004-nmos-cascode-bias.md) requires "
        f"at least **+{TARGET_MV:g} mV** per device. Compare 1000 × (abs(vds) − abs(vdss)) "
        "before rounding. Negative margins are below model saturation.", "",
        "| Device | Minimum mV | Corner | °C | VDD (V) | Misses | Target |",
        "|---|---|---|---|---|---|---|",
    ]
    misses = []
    for dev in STACKS:
        low = min(rows, key=lambda r: r["margins"][dev])
        failed = [r for r in rows if r["margins"][dev] < TARGET_MV]
        lines.append(f"| {dev.upper()} | {low['margins'][dev]:+.4f} | {coordinates(low)} | "
                     f"{len(failed)} | {'UNMET' if failed else 'met'} |")
        misses.extend(f"| {dev.upper()} | {coordinates(r)} | {r['margins'][dev]:+.6f} |"
                      for r in failed)
    if misses:
        lines += ["", "**Target UNMET** at the following points.", "",
                  "| Device | Corner | °C | VDD (V) | Margin mV |", "|---|---|---|---|---|",
                  *misses]
    else:
        lines += ["", "No misses on either stack."]
    return lines + [""]


def margin_tables(rows: list[dict]) -> list[str]:
    lines = ["## Saturation margins of all MOSFETs (mV)", ""]
    devices = list(bench.DEVICES)
    for i in range(0, len(devices), 9):
        group = devices[i:i + 9]
        lines += ["| Corner | °C | VDD (V) | " + " | ".join(d.upper() for d in group) + " |",
                  "|---" * (3 + len(group)) + "|"]
        for r in rows:
            values = " | ".join(f"{r['margins'][d]:+.2f}" for d in group)
            lines.append(f"| {coordinates(r)} | {values} |")
        lines.append("")
    return lines


def show_gain(value: float) -> str:
    return f"{value:.2f}" + (" **BELOW**" if value < TARGET_DB else "")


def main() -> None:
    tb = checked_bench()
    pdk = find_pdk(HERE.parent)
    pdk.check_osdi()
    commit = git("rev-parse", "--short", "HEAD")
    record_id = f"{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}-{commit}"
    out = HERE / "corners" / record_id
    work = HERE / "_build" / record_id
    points = build_grid(resolve_corners(tb.corners), tb.temperatures_c, [1.2])
    baseline = HERE / "corners" / BASELINE / "measurements.json.gz"
    old = json.loads(gzip.decompress(baseline.read_bytes()))
    if set(old) != {f"{p.corner.name}@{p.temp_c:g}" for p in points}:
        raise SystemExit("corner/temperature grid differs from the baseline")
    results, header = onejob.run(tb, pdk, points, work)
    out.mkdir(parents=True)
    raw = {f"{c}@{t:g}": m for (c, t), m in results.items()}
    (out / "measurements.json.gz").write_bytes(
        gzip.compress(json.dumps(raw, sort_keys=True).encode(), mtime=0))
    (out / "grid.envelope.json").write_text(json.dumps(header, indent=1) + "\n")
    job = ((header.get("environment") or {}).get("remote") or {}).get("job_id", "local")

    rows = []
    for p in points:
        ref = old[f"{p.corner.name}@{p.temp_c:g}"]
        for s, vdd in bench.SUPPLIES.items():
            rows.append({"corner": p.corner.name, "temp": p.temp_c, "vdd": vdd,
                         "old_gain": gain_db(ref, s), "old_idd": supply_ua(ref, s, OLD_FROM_VDD),
                         **point(results[(p.corner.name, p.temp_c)], s)})
    worst = min(rows, key=lambda x: x["a0"])

    def span(key):
        lo, hi = min(rows, key=lambda x: x[key]), max(rows, key=lambda x: x[key])
        return (f"{lo[key]:.2f} ({lo['corner']}, {lo['temp']:g} °C, {lo['vdd']} V) | "
                f"{hi[key]:.2f} ({hi['corner']}, {hi['temp']:g} °C, {hi['vdd']} V)")

    lines = [
        f"# Open-loop DC gain of `opamp_fc`: record {record_id}", "",
        "DR-0004 headroom check and characterisation against the [README](../../../README.md) "
        "**draft** gain target.", "",
        "## Result", "",
        f"**Worst DC gain over {len(rows)} points: {worst['a0']:.2f} dB** at "
        f"`{worst['corner']}`, {worst['temp']:g} °C, {worst['vdd']} V, "
        f"{'above' if worst['a0'] >= TARGET_DB else 'BELOW'} the {TARGET_DB:g} dB draft target "
        f"({worst['a0'] - TARGET_DB:+.2f} dB).", "",
        *headroom(rows),
        "## Conditions", "",
        "- Schematic (`design/opamp_fc.sch`), no layout parasitics, **mismatch off**.",
        "- 5 MOS corners × −40/27/125 °C × 1.08/1.20/1.32 V. Resistor and capacitor "
        "libraries at typical; resistor corners and the capacitor sweep are in "
        "`sim/compensation`.",
        "- Loop closed at DC through 1 GH with the inverting input returned through 1 F to AC ground. "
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
        f"| Smallest margin across all MOSFETs, mV | {span('margin_mv')} |", "",
        "The CMRR and PSRR+ rows cover systematic effects only. Phase margin and "
        "unity-gain frequency are at the typical resistor and the nominal capacitor "
        "only, on a 10-point-per-decade grid; `sim/compensation` is the record for both.", "",
        "## Gain at 1 Hz and total supply current", "",
        f"Old values come from [{BASELINE}]({BASELINE}.md). **BELOW** flags gains under "
        f"{TARGET_DB:g} dB. Idd sums absolute drain currents of M3, M4, M10, MBP and MBPC "
        "plus the 10 µA reference once. The old circuit also draws through MB4. "
        "ΔIdd is new minus old, computed before rounding. UGF and PM are for the new circuit.", "",
        "| Corner | °C | VDD (V) | Old dB | New dB | Old µA | New µA | ΔIdd µA | UGF MHz | PM ° |",
        "|---|---|---|---|---|---|---|---|---|---|",
        *(f"| {coordinates(x)} | {show_gain(x['old_gain'])} | {show_gain(x['a0'])} | "
          f"{x['old_idd']:.2f} | {x['idd']:.2f} | {x['idd'] - x['old_idd']:+.2f} | "
          f"{x['gbw']:.2f} | {x['pm']:.2f} |"
          for x in rows), "",
        *margin_tables(rows),
        "## Provenance", "",
        f"- PDK commit `{pdk.revision}` and repo commit `{commit}`.",
        f"- `design/netlist/opamp_fc.spice` sha256 `{sha(bench.NETLIST)}`",
        f"- `testbench/dcgain.spice` sha256 `{sha(HERE / 'testbench' / 'dcgain.spice')}`",
        f"- `testbench/tb.json` sha256 `{sha(HERE / 'testbench' / 'tb.json')}`",
        f"- klt job `{job}` with library and OSDI hashes in "
        f"[`grid.envelope.json`](../corners/{record_id}/grid.envelope.json).",
        f"- [Measurements](../corners/{record_id}/measurements.json.gz) "
        f"sha256 `{sha(out / 'measurements.json.gz')}`.",
        f"- [Baseline measurements](../corners/{BASELINE}/measurements.json.gz) "
        f"sha256 `{sha(baseline)}`.",
    ]
    (HERE / "records").mkdir(exist_ok=True)
    (HERE / "records" / f"{record_id}.md").write_text("\n".join(lines) + "\n")
    print(record_id, worst)


if __name__ == "__main__":
    main()
