#!/usr/bin/env python3
"""Run the input-pair offset bench and write its record.

    cd sim
    python3 input-pair-offset/bench.py            # (re)write the fragments
    python3 input-pair-offset/run.py simulate     # prints the record id
    python3 input-pair-offset/run.py simulate <id>  # finish an interrupted run
    python3 input-pair-offset/run.py report <id>  # record from the stored data

The Monte Carlo runs go through ``klt sim`` on the backend the host selects
(``KLT_SIM_BACKEND``). The two mismatch-off decks are one operating condition
each and run in local ngspice.
"""

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import bench  # noqa: E402
from harness import fleet, report, runner, testbench  # noqa: E402
from harness.corners import CORNERS, PvtPoint, register_corner  # noqa: E402
from harness.pdk import REPO_ROOT, find_pdk  # noqa: E402

for process in ("tt", "ss", "ff"):
    register_corner(f"{process}_mm", ("cap_typ", f"mos_{process}_mismatch", "res_typ"),
                    f"{process} with per-instance mismatch")

VDD = 1.2
N_ON, N_OFF, N_CORNER = 1000, 50, 300
SEED_ON, SEED_OFF, SEED_CORNER = 20261228, 30261228, 40261228
CHECK_SIZE = 3  # 16 um2, L = 0.5 um
OFF_SIZES = (0, 2)  # mismatch-off control: the sibling size and 4 um2, both polarities
ATTEMPTS = 6    # submissions per run when the fleet has no capacity
SIZES = range(len(bench.SIZES))


def jobs():
    """(tag, testbench name, corners, temperature, samples, seed)"""
    for i in SIZES:
        yield f"on-{i}", f"mc-on-{i}", ["tt_mm"], 27.0, N_ON, SEED_ON + i
    for i in OFF_SIZES:
        yield f"off-{i}", f"mc-off-{i}", ["tt_mm"], 27.0, N_OFF, SEED_OFF + i
    for temp in (-40.0, 125.0):
        yield (f"corner-{temp:g}c", f"mc-on-{CHECK_SIZE}", ["ss_mm", "ff_mm"], temp,
               N_CORNER, SEED_CORNER)


def write_csv(path: Path, rows: list[dict]) -> None:
    names = sorted(rows[0])
    lines = ["sample," + ",".join(names)]
    lines += [f"{i}," + ",".join(f"{r[n]:.8e}" for n in names) for i, r in enumerate(rows)]
    path.write_text("\n".join(lines) + "\n")


def read_csv(path: Path) -> list[dict]:
    head, *body = path.read_text().splitlines()
    names = head.split(",")[1:]
    return [dict(zip(names, map(float, line.split(",")[1:]))) for line in body]


def simulate(resume: str | None = None) -> str:
    """Monte Carlo runs already stored in a resumed bundle are not repeated."""
    pdk = find_pdk()
    pdk.check_osdi()
    git = report.git_provenance(REPO_ROOT)
    if resume:
        record_id, bundle = resume, HERE / "corners" / resume
        # The unfinished bundle itself must not mark the tree dirty.
        git["dirty"] = bool(report._git(
            "status", "--porcelain", "--", ".", ":!sim/input-pair-offset/corners",
            cwd=REPO_ROOT))
    else:
        record_id, bundle = report.reserve_record_id(REPO_ROOT, HERE, git=git)
    work = HERE / "_build" / record_id
    names = sorted({j[1] for j in jobs()} | {"deterministic", "systematic"})
    benches = {}
    for name in names:
        frozen = bundle / "frozen" / name
        benches[name] = testbench.load(frozen if resume else HERE / "testbench" / name)
        if not resume:
            testbench.freeze(benches[name], frozen)

    meta = {"git": git, "ngspice_local": runner.ngspice_version(),
            "pdk": {k: v for k, v in pdk.provenance().items() if k != "path"},
            "runs": {}}
    for name in ("deterministic", "systematic"):
        result = runner.run_point(benches[name], pdk, PvtPoint(CORNERS["tt"], 27.0, VDD, 0),
                                  work / name, timeout_s=900, log_dir=bundle / name)
        if result.status != "ok":
            raise SystemExit(f"{name}: {result.status}: {result.message}")
        (bundle / f"{name}.json").write_text(json.dumps(result.measurements, indent=1) + "\n")

    def one(job):
        tag, name, corners, temp, n, seed = job
        mc = bundle / "mc"
        envelope = mc / f"{tag}.envelope.json"
        if not all((mc / f"{tag}.{c}.csv").is_file() for c in corners):
            points = [PvtPoint(CORNERS[c], temp, VDD, i) for i, c in enumerate(corners)]
            for attempt in range(1, ATTEMPTS + 1):
                try:
                    samples, _ = fleet.run_mc(benches[name], pdk, points, n, seed,
                                              work / f"try{attempt}-{tag}", mc, tag)
                    break
                except RuntimeError as exc:
                    # Only a full fleet is worth retrying.
                    if "batch_no_capacity" not in str(exc) or attempt == ATTEMPTS:
                        raise
                    print(f"{tag}: no capacity, attempt {attempt}", flush=True)
            for corner, rows in samples.items():
                write_csv(mc / f"{tag}.{corner}.csv", rows)
        env = json.loads(envelope.read_text()).get("environment") or {}
        print(f"{tag}: done", flush=True)
        return tag, {"corners": corners, "temp_c": temp, "n": n, "seed": seed,
                     "engine_version": env.get("engine_version"),
                     "job_id": (env.get("remote") or {}).get("job_id")}

    with ThreadPoolExecutor(max_workers=4) as pool:
        meta["runs"] = dict(pool.map(one, list(jobs())))
    (bundle / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return record_id


# ---- statistics -----------------------------------------------------------

def stats(values: list[float]) -> dict:
    n = len(values)
    mean = math.fsum(values) / n
    m2, m3, m4 = (math.fsum((v - mean) ** k for v in values) / n for k in (2, 3, 4))
    sigma = math.sqrt(m2 * n / (n - 1))

    def chi2(z):  # Wilson-Hilferty quantile, n-1 degrees of freedom
        k = n - 1
        return k * (1 - 2 / (9 * k) + z * math.sqrt(2 / (9 * k))) ** 3

    return {
        "n": n, "mean": mean, "sigma": sigma,
        "lo": sigma * math.sqrt((n - 1) / chi2(1.959964)),
        "hi": sigma * math.sqrt((n - 1) / chi2(-1.959964)),
        "skew": m3 / m2 ** 1.5 if m2 else 0.0,
        "kurt": m4 / m2 ** 2 - 3 if m2 else 0.0,
        "bound": abs(mean) + 3 * sigma,
        "over7": sum(abs(v) > 7e-3 for v in values),
    }


def area(i: int) -> float:
    w, l = bench.SIZES[i]
    return w * l


def table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(r) + " |" for r in rows), ""]


def size_cells(f: str, i: int) -> list[str]:
    w, l = bench.SIZES[i]
    return [f.upper() + "MOS", f"{w:g} / {l:g}", f"{area(i):.3g}"]


def make_report(record_id: str) -> Path:
    bundle = HERE / "corners" / record_id
    meta = json.loads((bundle / "meta.json").read_text())
    det = json.loads((bundle / "deterministic.json").read_text())
    sysm = json.loads((bundle / "systematic.json").read_text())
    mc = bundle / "mc"
    on = {i: read_csv(mc / f"on-{i}.tt_mm.csv") for i in SIZES}
    off = {i: read_csv(mc / f"off-{i}.tt_mm.csv") for i in OFF_SIZES}
    keys = [(f, i) for f in bench.FLAVOURS for i in SIZES]

    def column(rows, name):
        return [r[name] for r in rows]

    st = {(f, i, v): stats(column(on[i], f"vos_{f}{i}{v}"))
          for f, i in keys for v in bench.VARIANTS}

    # Validity of every sample: the loop balanced and stayed off its limit.
    worst_res = max(abs(v) for rows in on.values() for r in rows
                    for k, v in r.items() if k.startswith("res_"))
    worst_vos = max(abs(v) for rows in on.values() for r in rows
                    for k, v in r.items() if k.startswith("vos_"))
    sys_err = max(abs(v) for k, v in sysm.items() if k.startswith("o2err_"))
    if worst_res > 1e-3 or worst_vos > 0.9 * bench.LOOP_LIMIT_V or sys_err > 1e-3:
        raise SystemExit(f"loop not balanced: {worst_res=} {worst_vos=} {sys_err=}")

    # Controls.
    off_spread = max(max(column(rows, k)) - min(column(rows, k))
                     for rows in off.values() for k in rows[0]
                     if k.startswith(("vos_", "delvto_", "vgs_")))
    twins = [abs(r["delvto_t1"] - r["delvto_t2"]) for rows in on.values() for r in rows]
    twin_v = [abs(r["vgs_t1"] - r["vgs_t2"]) for rows in on.values() for r in rows]
    if off_spread != 0 or min(twins) == 0:
        raise SystemExit(f"mismatch control failed: {off_spread=} {min(twins)=}")

    mv = lambda x: f"{x * 1e3:.3f}"
    L = [
        f"# Input pair offset by size: record {record_id}", "",
        "Characterisation for issue #5. No spec row is graded: the limits quoted "
        "from PR #7 are **proposed, not ratified**, apply to the whole amplifier, "
        "and ask for every grid point and three input common-mode values.", "",
        "## Conditions", "",
        f"- Differential pair with mirror load (load W and L equal to the pair's), ideal "
        f"{bench.I_TAIL * 1e6:g} µA tail, VCM {bench.VCM} V, VDD {VDD} V, schematic.",
        "- Offset is the differential input the ideal loop needs to bring the output to "
        "the diode node's voltage (random runs) or to VDD/2 behind a second stage "
        "(systematic runs).",
        f"- Monte Carlo: `mos_tt_mismatch`, 27 °C, N = {N_ON} per size, seeds "
        f"{SEED_ON}+size index; `mm_ok` set per device. Mismatch-off control: N = {N_OFF}, "
        f"seeds {SEED_OFF}+size index. Corner check: N = {N_CORNER} per corner, seed "
        f"{SEED_CORNER}.",
        "- Both polarities: NMOS pair with PMOS load, and PMOS pair with NMOS load.",
        "- Sizes: 1 / 4 / 16 / 64 µm² at L = 0.5 and 1.0 µm, plus 3.2 × 0.13 µm "
        "(the SG13G2 sibling's pair, for reference).", "",
        "## Controls", "",
        f"- Mismatch off (`mm_ok=0`, same section and seeds scheme): largest max − min over "
        f"all offsets and the two probe devices, sizes "
        f"{', '.join(f'{bench.SIZES[i][0]:g}/{bench.SIZES[i][1]:g}' for i in OFF_SIZES)} µm: **{off_spread:g}** (exactly zero).",
        f"- Mismatch on, two equal diode-connected NMOS (2 × 0.5 µm, 10 µA) in one deck: "
        f"their threshold draws differ in every one of {len(twins)} samples (smallest "
        f"|Δ`delvto`| {min(twins):.2e} V); rms Vgs difference "
        f"{mv(math.sqrt(math.fsum(v * v for v in twin_v) / len(twin_v)))} mV.",
        f"- Every Monte Carlo sample passed; loop residual at most {worst_res * 1e6:.1f} µV; "
        f"largest |offset| {mv(worst_vos)} mV against a loop limit of "
        f"{bench.LOOP_LIMIT_V * 1e3:g} mV.", "",
        "## Random offset (mV)", "",
        "`pair` and `load` turn mismatch on for those devices only. CI is the 95 % "
        "interval on σ (chi-square). RSS = √(pair² + load²) from the separate draws.", "",
    ]
    rows = []
    for f, i in keys:
        b, p, l = (st[f, i, v] for v in "bpl")
        rows.append(size_cells(f, i) + [
            mv(b["mean"]), mv(b["sigma"]), f"{mv(b['lo'])}–{mv(b['hi'])}", mv(p["sigma"]),
            mv(l["sigma"]), mv(math.hypot(p["sigma"], l["sigma"])),
            f"{b['skew']:+.2f} / {b['kurt']:+.2f}", mv(b["bound"]), f"{b['over7']}"])
    L += table(["Pair", "W / L µm", "WL µm²", "mean", "σ", "CI", "σ pair", "σ load", "RSS",
                "skew / ex. kurtosis", "\\|mean\\|+3σ", "\\|Vos\\|>7 mV"], rows)
    n_skew, n_kurt = math.sqrt(6 / N_ON), math.sqrt(24 / N_ON)
    flagged = [f"{f.upper()} {bench.SIZES[i][0]:g}/{bench.SIZES[i][1]:g}" for f, i in keys
               if abs(st[f, i, "b"]["skew"]) > 3 * n_skew
               or abs(st[f, i, "b"]["kurt"]) > 3 * n_kurt]
    L += [f"Normality screen (skew beyond ±{3 * n_skew:.2f} or excess kurtosis beyond "
          f"±{3 * n_kurt:.2f}, three standard errors): "
          + (", ".join(flagged) + " exceed it." if flagged else "no size exceeds it.")
          + " This is a moment screen, not a formal normality test.", ""]

    # Fit.
    model = {"n": 3.9, "p": 2.2}
    a_eff = lambda s, i, k=1.0: s * 1e3 * math.sqrt(area(i)) / math.sqrt(2) / k
    ratio = {(f, i): det[f"gmx3_{f}{i}"] / det[f"gmx1_{f}{i}"] for f, i in keys}
    L += ["## Mismatch coefficient", "",
          "The model file (`sg13g2_moslv_mismatch.lib`) gives a per-device one-sigma "
          "threshold shift of A / √(m·L·W) with A = 3.9 mV·µm (NMOS) and 2.2 mV·µm (PMOS). "
          "It also draws `factuo` (A = 0.005 and 0.0033, scaled the same way) and W and L "
          "(4 nm and 2 nm, not scaled by area). Effective coefficient here: "
          "A = σ·√(WL)/√2 for the pair, and the same divided by gm(load)/gm(pair) for the "
          "load.", ""]
    rows = []
    for f, i in keys:
        other = bench.other(f)
        rows.append(size_cells(f, i) + [
            f"{a_eff(st[f, i, 'p']['sigma'], i):.2f} ({model[f]})",
            f"{ratio[f, i]:.2f}",
            f"{a_eff(st[f, i, 'l']['sigma'], i, ratio[f, i]):.2f} ({model[other]})"])
    L += table(["Pair", "W / L µm", "WL µm²", "A pair (model)", "gm load / gm pair",
                "A load (model)"], rows)
    rows = []
    for f in bench.FLAVOURS:
        for length in (0.5, 1.0):
            group = [i for i in SIZES if bench.SIZES[i][1] == length]
            x = [math.log(area(i)) for i in group]
            y = [math.log(st[f, i, "p"]["sigma"]) for i in group]
            xm, ym = sum(x) / len(x), sum(y) / len(y)
            slope = (sum((a - xm) * (b - ym) for a, b in zip(x, y))
                     / sum((a - xm) ** 2 for a in x))
            fit = math.exp(sum(math.log(a_eff(st[f, i, "p"]["sigma"], i))
                               for i in group) / len(group))
            rows.append([f.upper() + "MOS", f"{length:g}", f"{fit:.3f}",
                         f"{model[f]}", f"{(fit / model[f] - 1) * 100:+.1f} %",
                         f"{slope:.3f}"])
    L += ["Fit over the four areas at each length, σ = √2·A/√(WL) (geometric mean of the "
          "per-size values). The free log-log slope is −0.5 if the area law holds. Each "
          f"σ carries about ±{1.96 / math.sqrt(2 * (N_ON - 1)) * 100:.1f} % sampling "
          "uncertainty.", ""]
    L += table(["Pair", "L µm", "fitted A (mV·µm)", "model A", "difference", "slope"], rows)

    # Systematic.
    L += ["## Systematic offset (mismatch off, mV)", "",
          "A second stage (the load's device type, same L) takes the first stage's output; "
          f"its current source is {bench.I_STAGE2 * 1e6:g} µA. k = J(second stage) / "
          "J(load) = (I6/W6) / (I_load/W_load). The load forces its own current density "
          "on the diode node; the second stage forces its density on the output node. "
          "When k ≠ 1 the two nodes differ by ΔV, and the input must supply ΔV / A1.", ""]
    rows = []
    for f, i in keys:
        a1 = det[f"a1_{f}{i}"]
        cells = size_cells(f, i) + [f"{a1:.1f}"]
        for k in bench.RATIOS:
            tag = f"{f}{i}{k}"
            cells += [mv(sysm[f"vos_{tag}"]), mv(sysm[f"dv_{tag}"] / a1)]
        rows.append(cells)
    L += table(["Pair", "W / L µm", "WL µm²", "A1 V/V"]
               + [h for k in bench.RATIOS.values() for h in (f"Vos k={k:g}", f"ΔV/A1 k={k:g}")],
               rows)
    at_one = {f: [sysm[f"vos_{f}{i}k10"] for i in SIZES] for f in bench.FLAVOURS}
    within = [f"{f.upper()}MOS {bench.SIZES[i][0]:g}/{bench.SIZES[i][1]:g}" for f, i in keys
              if abs(sysm[f"vos_{f}{i}k10"]) <= 1e-3]
    span = lambda v: f"{min(v) * 1e3:+.2f} to {max(v) * 1e3:+.2f} mV"
    L += ["**Causes**, neither in the input pair:", "",
          "1. The ratio of second-stage to mirror-load current density (k ≠ 1). It moves "
          "Vos by millivolts in either direction.",
          "2. At k = 1, what is left is the second-stage device and the diode-connected load "
          "having different Vds (channel-length modulation). Range at k = 1: NMOS pair "
          f"{span(at_one['n'])}, PMOS pair {span(at_one['p'])}.", "",
          "Within the proposed 1 mV systematic limit at k = 1 (this condition only): "
          + (", ".join(within) if within else "no size") + ".", "",
          "ΔV/A1 is the small-signal prediction and departs from the simulated value "
          "where ΔV is large (the 1 / 1 µm NMOS pair at k = 2 leaves the range where "
          "it applies). The tail source is ideal, so tail-mirror ratio error is not "
          "measured.", ""]

    # Sizing table.
    nv = lambda x: f"{x * 1e9:.0f}"
    L += ["## Size table (for #1 and #4)", "",
          "Cgg is one input device's gate capacitance at its bias point (D, S, B AC "
          "grounded; no Miller multiplication). Noise is input-referred noise of pair "
          "plus load. Offset is from the table above. Tail node is the pair's common "
          "source at VCM 0.6 V: the room an actual tail source gets is this value (NMOS "
          "pair) or VDD minus it (PMOS pair).", ""]
    rows = []
    for f, i in keys:
        tag = f"{f}{i}"
        rows.append(size_cells(f, i) + [
            f"{det['cgg_' + tag] * 1e15:.1f}", nv(det["en100_" + tag]),
            nv(det["en1k_" + tag]), f"{det['vn_' + tag] * 1e6:.1f}",
            mv(st[f, i, "b"]["sigma"]), mv(st[f, i, "b"]["bound"]),
            f"{det['vtail_' + tag]:.3f}"])
    L += table(["Pair", "W / L µm", "WL µm²", "Cgg fF", "en 100 Hz nV/√Hz",
                "en 1 kHz nV/√Hz", "noise 100 Hz–1 MHz µVrms", "σ mV",
                "\\|mean\\|+3σ mV", "tail node V"], rows)

    L += ["## Gate area needed for the proposed budget", "",
          "From each measured pair-plus-load σ, WL(min) = WL·(3σ / limit)², for the input "
          "pair with a load of the same W and L. It ignores the mean, the systematic part, "
          "later stages, corners and temperature, so it is a floor, not a size. Values "
          "are the range over the four areas at each length.", ""]
    rows = []
    for f in bench.FLAVOURS:
        for length in (0.5, 1.0):
            group = [i for i in SIZES if bench.SIZES[i][1] == length]
            cells = [f.upper() + "MOS", f"{length:g}"]
            for limit in (7e-3, 6.3e-3, 2.25e-3):
                need = [area(i) * (3 * st[f, i, "b"]["sigma"] / limit) ** 2 for i in group]
                cells.append(f"{min(need):.1f}–{max(need):.1f}")
            rows.append(cells)
    L += table(["Pair", "L µm", "≤ 7 mV (limit)", "≤ 6.3 mV (design)", "≤ 2.25 mV (stretch)"],
               rows)
    L += ["The PMOS-pair figures are set by its NMOS load (compare the σ pair and σ load "
          "columns above): the model's NMOS coefficient is the larger and gm(load)/gm(pair) "
          "exceeds 1. That follows from the equal-size convention here. #4 can size the "
          "load separately: σ² = σ(pair)² + σ(load)².", ""]

    w, l = bench.SIZES[CHECK_SIZE]
    L += [f"## Corner and temperature check ({w:g} / {l:g} µm, pair + load)", ""]
    rows = []
    for f in bench.FLAVOURS:
        tag = f"vos_{f}{CHECK_SIZE}b"
        base = st[f, CHECK_SIZE, "b"]
        rows.append([f.upper() + "MOS", "tt", "27", str(N_ON), mv(base["mean"]),
                     mv(base["sigma"]), f"{mv(base['lo'])}–{mv(base['hi'])}"])
        for temp in (-40, 125):
            for corner in ("ss_mm", "ff_mm"):
                s = stats(column(read_csv(mc / f"corner-{temp}c.{corner}.csv"), tag))
                rows.append([f.upper() + "MOS", corner[:2], str(temp), str(N_CORNER),
                             mv(s["mean"]), mv(s["sigma"]), f"{mv(s['lo'])}–{mv(s['hi'])}"])
    L += table(["Pair", "corner", "°C", "N", "mean mV", "σ mV", "CI mV"], rows)

    engines = sorted({str(r["engine_version"]) for r in meta["runs"].values()})
    jobids = [f"{t} `{r['job_id']}`" for t, r in meta["runs"].items() if r["job_id"]]
    pdk = meta["pdk"]
    L += ["## Environment and raw data", "",
          f"- Code commit `{meta['git']['commit']}`"
          + (" (dirty tree)" if meta["git"]["dirty"] else "")
          + ". The record id carries the commit the run started at; it was resumed after "
          "fleet capacity refusals, with the same frozen netlists and seeds. The stored "
          "envelope headers omit klt's per-sample `coverage` and `corner_ids` lists.",
          f"- PDK `{pdk['variant']}` at `{pdk['version']}`",
          f"- ngspice, Monte Carlo (from klt): {', '.join(engines)}; "
          f"local decks: {meta['ngspice_local']}",
          f"- Batch jobs: {', '.join(jobids) if jobids else 'none (local backend)'}",
          f"- `../corners/{record_id}/`: frozen fragments and manifests, per-sample CSV, "
          "`klt sim` requests and envelope headers (per-sample rows are in the CSV), "
          "mismatch-off decks and logs, `meta.json` with model-file SHA-256.", ""]
    out = HERE / "records" / f"{record_id}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(L))
    report.finalize_bundle(bundle)
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["simulate"] and len(sys.argv) <= 3:
        print(simulate(*sys.argv[2:]))
    elif len(sys.argv) == 3 and sys.argv[1] == "report":
        print(make_report(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
