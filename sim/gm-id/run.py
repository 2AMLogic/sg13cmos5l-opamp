#!/usr/bin/env python3
"""Run the gm/ID bench and write its record.

    cd sim
    python3 gm-id/bench.py                 # (re)write the fragment and manifest
    python3 gm-id/run.py simulate          # prints the record id
    python3 gm-id/run.py report <id> <sibling.csv> <sibling-commit>

``simulate`` sends one ``klt sim`` request per temperature (five corners each)
through the harness fleet module. ``report`` writes records/<id>.md from the
stored data and compares the 27 C, 0.6 V rows with the SG13G2 sibling's CSV.
A finished record is never rewritten.
"""

import csv
import datetime as dt
import gzip
import hashlib
import json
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

COLUMNS = ("device", "length_um", "corner", "temp_c", "vds_v", "vsb_v", "vgs_v",
           *bench.QUANTITIES)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()


def simulate() -> None:
    tb = testbench.load(HERE / "testbench")
    pdk = find_pdk(HERE.parent)
    pdk.check_osdi()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    record_id = f"{stamp}-{git('rev-parse', '--short', 'HEAD')}"
    out = HERE / "corners" / record_id
    work = HERE / "_build" / record_id
    out.mkdir(parents=True)
    points = build_grid(resolve_corners(tb.corners), tb.temperatures_c, [bench.VDD])
    results = fleet.run_grid(tb, pdk, points, work)
    failed = [f"{r.point.corner.name}@{r.point.temp_c:g}: {r.message}"
              for r in results if r.status != "ok"]
    if failed:
        raise SystemExit("\n".join(failed))
    rows = []
    for r in results:
        m = r.measurements
        for tag, f, l, c, vgs in bench.devices():
            vds, vsb = bench.CONDITIONS[c]
            rows.append([f, f"{l:g}", r.point.corner.name, f"{r.point.temp_c:g}",
                         f"{vds:g}", f"{vsb:g}", f"{vgs:g}",
                         *(f"{m[f'{q}_{tag}']:.6e}" for q in bench.QUANTITIES)])
    text = "\n".join(",".join(x) for x in [COLUMNS, *rows]) + "\n"
    (out / "gmid.csv.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    for env in sorted(work.glob("*.envelope.json")):
        data = json.loads(env.read_text())
        header = {k: v for k, v in data.items()
                  if k not in ("corners", "measurements", "coverage")}
        (out / env.name).write_text(json.dumps(header, indent=1) + "\n")
    print(record_id)


def load(record_id: str) -> dict:
    """``{(device, L, corner, temp, vds, vsb, vgs): {quantity: value}}``"""
    text = gzip.decompress((HERE / "corners" / record_id / "gmid.csv.gz").read_bytes())
    out = {}
    for row in csv.DictReader(text.decode().splitlines()):
        key = (row["device"], float(row["length_um"]), row["corner"], float(row["temp_c"]),
               float(row["vds_v"]), float(row["vsb_v"]), float(row["vgs_v"]))
        out[key] = {q: float(row[q]) for q in bench.QUANTITIES}
    expected = 15 * sum(1 for _ in bench.devices())
    if len(out) != expected:
        raise SystemExit(f"{record_id}: {len(out)} rows, expected {expected}")
    return out


def at_gm_id(data, device, l, corner, temp, vds, target, vsb=0.0) -> dict | None:
    """Values at gm/ID = ``target`` (1/V), linear in gm/ID between swept points
    on the falling (moderate-to-strong inversion) side of the peak."""
    pts = []
    for vgs in bench.VGS:
        q = data[(device, l, corner, temp, vds, vsb, vgs)]
        pts.append((q["gm"] / q["ids"], vgs, q))
    peak = max(range(len(pts)), key=lambda i: pts[i][0])
    for (a, va, qa), (b, vb, qb) in zip(pts[peak:], pts[peak + 1:]):
        if a >= target >= b and a > b:
            t = (a - target) / (a - b)
            out = {k: qa[k] + t * (qb[k] - qa[k]) for k in qa}
            out["vgs"] = va + t * (vb - va)
            return out
    return None


def report(record_id: str, sibling_csv: str, sibling_commit: str) -> None:
    path = HERE / "records" / f"{record_id}.md"
    if path.exists():
        raise SystemExit(f"{path} exists; a finished record is never rewritten")
    data = load(record_id)
    raw = Path(sibling_csv).read_bytes()
    sib = {}
    for r in csv.DictReader(raw.decode().splitlines()):
        key = (r["device"][0], float(r["length_um"][:-1]), r["corner"][4:],
               round(float(r["vgs_v"]), 2))
        sib[key] = r

    # Comparison over every shared point that is out of deep subthreshold.
    names = {"ids": "ids_a", "gm": "gm_s", "gds": "gds_s", "cgg": "cgg_f"}
    diff = {(d, q): [] for d in "np" for q in names}
    for (d, l, corner, vgs), r in sib.items():
        key = (d, l, corner, 27.0, 0.6, 0.0, vgs)
        if key in data and float(r["ids_a"]) >= 1e-7:
            for q, col in names.items():
                diff[(d, q)].append(data[key][q] / float(r[col]) - 1)

    tb_json = (HERE / "testbench" / "tb.json").read_bytes()
    frag = (HERE / "testbench" / "gmid.spice").read_bytes()
    envs = [json.loads(p.read_text())
            for p in sorted((HERE / "corners" / record_id).glob("*.envelope.json"))]
    pdk = find_pdk(HERE.parent)
    out = [f"# gm/ID of the LV MOS devices: record {record_id}", "",
           "Characterisation for issue #4. No spec row is graded.", "",
           "## Conditions", "",
           f"- `sg13_lv_nmos` and `sg13_lv_pmos`, W = {bench.W_UM} µm, ng = 1, m = 1; "
           f"L = {', '.join(f'{l:g}' for l in bench.LENGTHS)} µm.",
           "- Corners tt, ss, ff, sf, fs; −40, 27, 125 °C; schematic, no layout parasitics.",
           "- (|Vds|, |Vsb|) = " + ", ".join(
               f"({a:g}, {b:g}) V" for a, b in bench.CONDITIONS.values()) + ".",
           f"- |Vgs| {bench.VGS[0]:g} to {bench.VGS[-1]:g} V in 0.04 V steps.",
           "- `ids`, `gm`, `gds`, `vth`: model operating-point values (`vth` is the model's "
           "own, not a constant-current value). `cgg`: gate AC current at "
           f"{bench.FREQ / 1e6:g} MHz, including overlap.", "",
           "## Provenance", "",
           f"- PDK commit `{pdk.revision}`.",
           f"- `tb.json` sha256 `{hashlib.sha256(tb_json).hexdigest()}`",
           f"- `gmid.spice` sha256 `{hashlib.sha256(frag).hexdigest()}`",
           "- Model files and OSDI objects shipped with each job are hashed in "
           f"`corners/{record_id}/*.envelope.json` (`environment.staged_model_inputs`)."]
    for e in envs:
        remote = (e.get("environment") or {}).get("remote") or {}
        out.append(f"- klt job `{remote.get('job_id', 'local')}`")
    out += [f"- Data: `corners/{record_id}/gmid.csv.gz` ({len(data)} rows).", "",
            "## At a common inversion level (gm/ID = 16 /V, |Vds| = 0.3 V, Vsb = 0)", "",
            "`Id/W` in µA/µm, `gm/gds` dimensionless. The worst column is the lowest "
            "`gm/gds` over the 15 corner and temperature points.", "",
            "| Device | L µm | gm/gds tt 27 °C | gm/gds worst | worst at | Id/W tt 27 °C | "
            "Vgs tt 27 °C | Vgs max | fT tt 27 °C GHz |", "|---|---|---|---|---|---|---|---|---|"]
    for d in "np":
        for l in bench.LENGTHS:
            typ = at_gm_id(data, d, l, "tt", 27.0, 0.3, 16)
            all_ = {(c, t): at_gm_id(data, d, l, c, t, 0.3, 16)
                    for c in ("tt", "ss", "ff", "sf", "fs") for t in (-40.0, 27.0, 125.0)}
            if any(v is None for v in all_.values()):
                raise SystemExit(f"gm/ID 16 not reached: {d} {l}")
            worst = min(all_, key=lambda k: all_[k]["gm"] / all_[k]["gds"])
            w = all_[worst]
            out.append(
                f"| {d.upper()}MOS | {l:g} | {typ['gm'] / typ['gds']:.1f} | "
                f"{w['gm'] / w['gds']:.1f} | {worst[0]} {worst[1]:g} °C | "
                f"{typ['ids'] / bench.W_UM * 1e6:.3f} | {typ['vgs']:.3f} | "
                f"{max(v['vgs'] for v in all_.values()):.3f} | "
                f"{typ['gm'] / (2 * 3.14159265 * typ['cgg']) / 1e9:.2f} |")
    out += ["", "## Effect of Vds (tt, 27 °C, gm/ID = 16 /V, gm/gds)", "",
            "| Device | L µm | 0.15 V | 0.3 V | 0.6 V |", "|---|---|---|---|---|"]
    for d in "np":
        for l in bench.LENGTHS:
            cells = []
            for vds in (0.15, 0.3, 0.6):
                q = at_gm_id(data, d, l, "tt", 27.0, vds, 16)
                cells.append(f"{q['gm'] / q['gds']:.1f}")
            out.append(f"| {d.upper()}MOS | {l:g} | " + " | ".join(cells) + " |")
    out += ["", "## Comparison with the SG13G2 sibling", "",
            f"Sibling `sg13g2-opamp` at `{sibling_commit}`, "
            f"`sim/gm-id-characterization/records/{Path(sibling_csv).name}` "
            f"(sha256 `{hashlib.sha256(raw).hexdigest()}`), PDK release v0.3.0. "
            "Matched on device, L (0.13, 0.26, 0.52, 1.04 µm), corner, |Vgs|, "
            "27 °C and |Vds| = 0.6 V; rows with sibling Id ≥ 100 nA. "
            "The figure is this record / sibling − 1.", "",
            "The sibling takes `gm` as a 20 mV-grid derivative of Id and `gds` as a "
            "±20 mV difference; this record reads the model's values, so a `gm` "
            "difference includes that method difference.", "",
            "| Device | Quantity | points | median | largest magnitude |", "|---|---|---|---|---|"]
    for d in "np":
        for q in names:
            v = sorted(diff[(d, q)])
            out.append(f"| {d.upper()}MOS | {q} | {len(v)} | {v[len(v) // 2] * 100:+.3f} % | "
                       f"{max(map(abs, v)) * 100:.3f} % |")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(out) + "\n")
    print(path)


if __name__ == "__main__":
    if sys.argv[1] == "simulate":
        simulate()
    else:
        report(*sys.argv[2:])
