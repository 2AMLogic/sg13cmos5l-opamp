#!/usr/bin/env python3
"""Run the input-pair offset bench and write its record.

    cd sim
    python3 input-pair-offset/bench.py            # (re)write the fragments
    python3 input-pair-offset/run.py simulate     # prints the record id
    python3 input-pair-offset/run.py simulate <id>  # finish an interrupted run
    python3 input-pair-offset/run.py report <id>  # record from the stored data
    python3 input-pair-offset/run.py revise <id>  # rerun the local decks into a new
                                                  # record that reuses <id>'s samples

A finished record is never rewritten: ``simulate <id>`` refuses it and
``report <id>`` only checks that the stored data still reproduce it.

The Monte Carlo runs go through ``klt sim`` on the backend the host selects
(``KLT_SIM_BACKEND``). The two mismatch-off decks are one operating condition
each and run in local ngspice.
"""

import json
import math
import os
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
    """Atomic: a CSV under its final name is a completed one."""
    names = sorted(rows[0])
    lines = ["sample," + ",".join(names)]
    lines += [f"{i}," + ",".join(f"{r[n]:.8e}" for n in names) for i, r in enumerate(rows)]
    part = path.with_name(path.name + ".part")
    part.write_text("\n".join(lines) + "\n")
    os.replace(part, path)


def read_csv(path: Path, names, n: int) -> list[dict]:
    """The ``n`` samples of a stored CSV; anything but exactly the expected
    columns and indices 0 .. n-1, all finite, is refused."""
    text = path.read_text()
    head, *body = text.splitlines() or [""]
    names = sorted(names)
    if head.split(",") != ["sample", *names] or len(body) != n or not text.endswith("\n"):
        raise SystemExit(f"{path}: expected columns of the bench and {n} rows, "
                         f"found {len(body)} rows")
    rows = []
    for i, line in enumerate(body):
        index, *values = line.split(",")
        row = dict(zip(names, map(float, values)))
        if index != str(i) or len(values) != len(names) or not all(
                map(math.isfinite, row.values())):
            raise SystemExit(f"{path}: bad row {i}")
        rows.append(row)
    return rows


def load_job(mc: Path, job, names) -> dict[str, list[dict]]:
    """A stored run, checked against the parameters ``jobs()`` asks for."""
    tag, _, corners, temp, n, seed = job
    request = json.loads((mc / f"{tag}.request.json").read_text())
    found = (request["monte_carlo"], request["corners"]["temperature_c"],
             [p["name"] for p in request["corners"]["process"]],
             sorted(m["name"] for m in request["measurements"]),
             f".param vdd_val={VDD!r}" in (mc / f"{tag}.spice").read_text().splitlines())
    wanted = ({"n": n, "seed": seed, "vary": "mismatch"}, [temp], corners, sorted(names), True)
    if found != wanted:
        raise SystemExit(f"{mc / tag}: stored run parameters differ from the bench's")
    return {c: read_csv(mc / f"{tag}.{c}.csv", names, n) for c in corners}


def check_loop(runs: dict) -> tuple[float, float]:
    """Largest loop residual and |offset| over every sample of every run; a
    sample whose loop did not balance, or sat at its limit, is refused."""
    values = [(k, abs(v)) for by_corner in runs.values() for rows in by_corner.values()
              for r in rows for k, v in r.items()]
    worst_res = max(v for k, v in values if k.startswith("res_"))
    worst_vos = max(v for k, v in values if k.startswith("vos_"))
    if worst_res > 1e-3 or worst_vos > 0.9 * bench.LOOP_LIMIT_V:
        raise SystemExit(f"loop not balanced: {worst_res=} {worst_vos=}")
    return worst_res, worst_vos


def record_path(record_id: str) -> Path:
    return HERE / "records" / f"{record_id}.md"


def check_unfinished(record_id: str) -> None:
    bundle = HERE / "corners" / record_id
    if record_path(record_id).exists() or not (bundle / report.INCOMPLETE_MARKER).is_file():
        raise SystemExit(f"{record_id}: not an unfinished bundle; finalized evidence "
                         "is not resumed")


LOCAL_DECKS = ("deterministic", "systematic",
               *(f"control-{key}" for key in bench.CONTROLS))


def run_local(name: str, tb, pdk, bundle: Path, work: Path) -> None:
    result = runner.run_point(tb, pdk, PvtPoint(CORNERS["tt"], 27.0, VDD, 0),
                              work / name, timeout_s=900, log_dir=bundle / name)
    if result.status != "ok":
        raise SystemExit(f"{name}: {result.status}: {result.message}")
    (bundle / f"{name}.json").write_text(json.dumps(result.measurements, indent=1) + "\n")


def environment(pdk, git: dict) -> dict:
    return {"git": git, "ngspice_local": runner.ngspice_version(),
            "pdk": {k: v for k, v in pdk.provenance().items() if k != "path"}}


def simulate(resume: str | None = None) -> str:
    """Monte Carlo runs already stored in an unfinished bundle are verified and
    not repeated."""
    if resume:
        check_unfinished(resume)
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
    names = sorted({j[1] for j in jobs()} | set(LOCAL_DECKS))
    benches = {}
    for name in names:
        frozen = bundle / "frozen" / name
        benches[name] = testbench.load(frozen if resume else HERE / "testbench" / name)
        if not resume:
            testbench.freeze(benches[name], frozen)

    meta = {**environment(pdk, git), "runs": {}}
    for name in LOCAL_DECKS:
        run_local(name, benches[name], pdk, bundle, work)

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
        load_job(mc, job, benches[name].measure)
        env = json.loads(envelope.read_text()).get("environment") or {}
        print(f"{tag}: done", flush=True)
        return tag, {"corners": corners, "temp_c": temp, "n": n, "seed": seed,
                     "engine_version": env.get("engine_version"),
                     "job_id": (env.get("remote") or {}).get("job_id")}

    with ThreadPoolExecutor(max_workers=4) as pool:
        meta["runs"] = dict(pool.map(one, list(jobs())))
    (bundle / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return record_id


def revise(source: str) -> str:
    """A new bundle: the local decks run again, the Monte Carlo samples are
    read from ``source``, which is not touched."""
    old = HERE / "corners" / source
    old_meta = json.loads((old / "meta.json").read_text())
    for name in sorted({j[1] for j in jobs()}):
        fragment = f"{name}/{name}.spice"
        if (old / "frozen" / fragment).read_text() != (HERE / "testbench" / fragment).read_text():
            raise SystemExit(f"{name}: circuit changed since {source}; simulate again")
    pdk = find_pdk()
    pdk.check_osdi()
    git = report.git_provenance(REPO_ROOT)
    env = environment(pdk, git)
    if env["pdk"]["input_sha256"] != old_meta["pdk"]["input_sha256"]:
        raise SystemExit(f"PDK inputs differ from {source}'s; simulate again")
    record_id, bundle = report.reserve_record_id(REPO_ROOT, HERE, git=git)
    for name in LOCAL_DECKS:
        tb = testbench.load(HERE / "testbench" / name)
        testbench.freeze(tb, bundle / "frozen" / name)
        run_local(name, tb, pdk, bundle, HERE / "_build" / record_id)
        print(f"{name}: done", file=sys.stderr, flush=True)
    meta = {**env, "runs": old_meta["runs"], "mc_source": source,
            "mc_commit": old_meta["git"]["commit"]}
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


def superseding(source: str, det: dict, keys) -> list[str]:
    old = json.loads((HERE / "corners" / source / "deterministic.json").read_text())
    rows = [size_cells(f, i) + [f"{old[f'cgg_{f}{i}'] * 1e15:.1f}",
                                f"{det[f'cgg_{f}{i}'] * 1e15:.1f}"] for f, i in keys]
    return [f"## Supersedes record {source}", "",
            "1. Its Cgg column is wrong: the replica device drew its DC current through "
            "the 1 GΩ bias resistors, which moved its source and drain off the pair's "
            "voltages. The replica's bias is now buffered and checked.",
            "2. It attributed all of the systematic offset at k = 1 to Vds. Part of it "
            "is M6's geometry; see 'What is left at k = 1'.",
            "3. The stored Monte Carlo samples are now verified (run parameters, sample "
            "indices, and loop balance in every run including the corner runs) before "
            "they are reported. The samples themselves are unchanged.", "",
            *table(["Pair", "W / L µm", "WL µm²", "Cgg fF, superseded", "Cgg fF"], rows)]


def size_cells(f: str, i: int) -> list[str]:
    w, l = bench.SIZES[i]
    return [f.upper() + "MOS", f"{w:g} / {l:g}", f"{area(i):.3g}"]


def make_report(record_id: str) -> Path:
    """Write the record of an unfinished bundle; for a finished one, only check
    that the stored data still give the same text."""
    out = record_path(record_id)
    if out.exists():
        try:
            text = render(record_id)
        except (OSError, KeyError) as exc:
            raise SystemExit(f"{record_id}: finalized by an earlier bench version and "
                             f"left untouched (cannot replay: {exc!r})")
        if text != out.read_text():
            raise SystemExit(f"{record_id}: stored data do not reproduce the finalized "
                             "record; it was left untouched")
        return out
    check_unfinished(record_id)
    text = render(record_id)
    out.parent.mkdir(exist_ok=True)
    with out.open("x") as handle:
        handle.write(text)
    report.finalize_bundle(HERE / "corners" / record_id)
    return out


def render(record_id: str) -> str:
    bundle = HERE / "corners" / record_id
    meta = json.loads((bundle / "meta.json").read_text())
    det = json.loads((bundle / "deterministic.json").read_text())
    sysm = json.loads((bundle / "systematic.json").read_text())
    source = meta.get("mc_source", record_id)
    mc = HERE / "corners" / source / "mc"
    ctl = {key: json.loads((bundle / f"control-{key}.json").read_text())
           for key in bench.CONTROLS}
    runs = {job[0]: load_job(mc, job, testbench.load(
        HERE / "corners" / source / "frozen" / job[1]).measure) for job in jobs()}
    on = {i: runs[f"on-{i}"]["tt_mm"] for i in SIZES}
    off = {i: runs[f"off-{i}"]["tt_mm"] for i in OFF_SIZES}
    keys = [(f, i) for f in bench.FLAVOURS for i in SIZES]

    def column(rows, name):
        return [r[name] for r in rows]

    st = {(f, i, v): stats(column(on[i], f"vos_{f}{i}{v}"))
          for f, i in keys for v in bench.VARIANTS}

    # Validity of every sample: the loop balanced and stayed off its limit.
    worst_res, worst_vos = check_loop(runs)
    sys_err = max(abs(v) for d in (sysm, *ctl.values()) for k, v in d.items()
                  if k.startswith("o2err_"))
    if sys_err > 1e-3:
        raise SystemExit(f"loop not balanced: {sys_err=}")
    # The capacitance replica must sit at the pair's own operating point.
    replica_err = max(abs(det[f"r{a}_{f}{i}"] - det[f"v{b}_{f}{i}"])
                      for f, i in keys for a, b in (("cs", "tail"), ("cd", "d1")))
    if replica_err > 1e-4:
        raise SystemExit(f"capacitance replica is off its bias point: {replica_err=}")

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
        *(superseding(source, det, keys) if source != record_id else []),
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
    parts = {"base": lambda f, i: sysm[f"vos_{f}{i}k10"],
             **{key: (lambda f, i, key=key: ctl[key][f"vos_{f}{i}{key}"])
                for key in bench.CONTROLS}}
    span = lambda key, f: (f"{min(parts[key](f, i) for i in SIZES) * 1e3:+.3f} to "
                           f"{max(parts[key](f, i) for i in SIZES) * 1e3:+.3f} mV")
    within = lambda key: ", ".join(
        f"{f.upper()}MOS {bench.SIZES[i][0]:g}/{bench.SIZES[i][1]:g}" for f, i in keys
        if abs(parts[key](f, i)) <= 1e-3) or "no size"
    n_units = round(bench.I_STAGE2 / (bench.I_TAIL / 2))
    L += ["### What is left at k = 1 (mV)", "",
          f"The table above builds M6 as one device {n_units} times as wide as the mirror "
          "device, so at k = 1 it differs from the diode-connected load in geometry as "
          f"well as in Vds. Controls: M6 as {n_units} mirror-sized units, and the "
          "second-stage output held at the diode node (equal drain-source voltages) "
          "instead of VDD/2.", ""]
    L += table(["Pair", "W / L µm", "WL µm²", "wide M6, VDD/2 (table above)",
                "wide M6, diode node", "unit M6, VDD/2", "unit M6, diode node"],
               [size_cells(f, i) + [mv(parts[key](f, i)) for key in parts] for f, i in keys])
    worst_matched = max(abs(parts["ud"](f, i)) for f, i in keys)
    L += ["**Causes**, neither in the input pair:", "",
          "1. The ratio of second-stage to mirror-load current density (k ≠ 1).",
          "2. At k = 1, two separate contributions. **Device geometry** (one wide M6 "
          "against mirror-sized devices) is what remains with equal Vds (wide M6, diode "
          f"node): NMOS pair {span('wd', 'n')}, PMOS pair {span('wd', 'p')}. **Vds** "
          "(channel-length modulation) is what remains with matched geometry (unit M6, "
          f"VDD/2): NMOS pair {span('uh', 'n')}, PMOS pair {span('uh', 'p')}.",
          f"3. With both removed (unit M6, diode node) at most {worst_matched * 1e6:.2f} µV "
          "is left. The two contributions need not add linearly.", "",
          "Within the proposed 1 mV systematic limit at k = 1 (this condition only), wide "
          f"M6 at VDD/2: {within('base')}. Unit M6 at VDD/2: {within('uh')}.", "",
          "ΔV/A1 is the small-signal prediction and departs from the simulated value "
          "where ΔV is large (the 1 / 1 µm NMOS pair at k = 2 leaves the range where "
          "it applies). The k = 0.5 and 2 columns use the wide M6. The tail source is "
          "ideal, so tail-mirror ratio error is not measured.", ""]

    # Sizing table.
    nv = lambda x: f"{x * 1e9:.0f}"
    L += ["## Size table (for #1 and #4)", "",
          "Cgg is one input device's gate capacitance at its bias point (D, S, B AC "
          "grounded; no Miller multiplication), from a replica whose source and drain are "
          f"within {replica_err * 1e6:.1f} µV of the pair's. Noise is input-referred noise of pair "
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
                s = stats(column(runs[f"corner-{temp}c"][corner], tag))
                rows.append([f.upper() + "MOS", corner[:2], str(temp), str(N_CORNER),
                             mv(s["mean"]), mv(s["sigma"]), f"{mv(s['lo'])}–{mv(s['hi'])}"])
    L += table(["Pair", "corner", "°C", "N", "mean mV", "σ mV", "CI mV"], rows)

    engines = sorted({str(r["engine_version"]) for r in meta["runs"].values()})
    jobids = [f"{t} `{r['job_id']}`" for t, r in meta["runs"].items() if r["job_id"]]
    pdk = meta["pdk"]
    L += ["## Environment and raw data", "",
          f"- Code commit `{meta['git']['commit']}`"
          + (" (dirty tree)" if meta["git"]["dirty"] else "") + ".",
          (f"- Monte Carlo samples are those of record {source} (code commit "
           f"`{meta['mc_commit']}`), verified and not rerun."
           if source != record_id else "- Monte Carlo samples were run for this record.")
          + " The stored envelope headers omit klt's per-sample `coverage` and "
          "`corner_ids` lists.",
          f"- PDK `{pdk['variant']}` at `{pdk['version']}`",
          f"- ngspice, Monte Carlo (from klt): {', '.join(engines)}; "
          f"local decks: {meta['ngspice_local']}",
          f"- Batch jobs: {', '.join(jobids) if jobids else 'none (local backend)'}",
          f"- `../corners/{record_id}/`: frozen fragments and manifests, local decks, "
          "logs and results, `meta.json` with model-file SHA-256.",
          f"- `../corners/{source}/mc/`: per-sample CSV, `klt sim` requests and envelope "
          "headers (per-sample rows are in the CSV), netlists.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    if sys.argv[1:2] == ["simulate"] and len(sys.argv) <= 3:
        print(simulate(*sys.argv[2:]))
    elif len(sys.argv) == 3 and sys.argv[1] == "report":
        print(make_report(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "revise":
        print(revise(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
