#!/usr/bin/env python3
"""First-order estimates of the topology options from the gm/ID record.

    cd sim && python3 topology/estimate.py <gm-id record id>

Writes topology/records/<id>.md. No simulation: each device is looked up in the
record at its current density (I/W) and assumed Vds, and the figures follow
from the formulas printed in the record. Every corner and temperature is
evaluated; typical and the worst point of each figure are reported.
"""

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "gm-id"))

import bench  # noqa: E402
import run  # noqa: E402

VDD = 1.08
VCM = VDD / 2
#: sigma(dVth) of one device = A / sqrt(W L), mV um (pinned PDK mismatch file;
#: measured 3.92-3.93 and 2.26-2.37 in input-pair-offset record 20261229-010638).
A_VT = {"n": 3.9e-3, "p": 2.2e-3}
VDS_MIN = 0.1
CORNERS = ("tt", "ss", "ff", "sf", "fs")
TEMPS = (-40.0, 27.0, 125.0)
VDS_POINTS = (0.15, 0.3, 0.6)

U = 1e-6
EXTRAPOLATED = set()
# role: (polarity, L um, W um, I A, assumed |Vds| V)
OPTIONS = {
    "R. SG13G2 sibling as built (check of the method)": {
        "kind": "simple", "bias": 10 * U, "branches": (10 * U, 54 * U),
        "in": ("n", 0.13, 3.2, 5 * U, 0.3), "load": ("p", 0.52, 1.04, 5 * U, 0.3),
        "tail": ("n", 0.52, 2.2, 10 * U, 0.3), "g2": ("p", 1.04, 33, 54 * U, 0.6),
        "l2": ("n", 0.52, 11.9, 54 * U, 0.6)},
    "A1. Present circuit, L = 1.04 um": {
        "kind": "simple", "bias": 10 * U, "branches": (20 * U, 32 * U),
        "in": ("n", 1.04, 60, 10 * U, 0.3), "load": ("p", 1.04, 26.4, 10 * U, 0.3),
        "tail": ("n", 2.08, 50, 20 * U, 0.3), "g2": ("p", 1.04, 84, 32 * U, 0.6),
        "l2": ("n", 2.08, 32, 32 * U, 0.6)},
    "A2. Present circuit, L = 2.08 um": {
        "kind": "simple", "bias": 10 * U, "branches": (20 * U, 32 * U),
        "in": ("n", 2.08, 120, 10 * U, 0.3), "load": ("p", 2.08, 52.8, 10 * U, 0.3),
        "tail": ("n", 2.08, 50, 20 * U, 0.3), "g2": ("p", 2.08, 168, 32 * U, 0.6),
        "l2": ("n", 2.08, 32, 32 * U, 0.6)},
    "B. Telescopic cascode first stage": {
        "kind": "tele", "bias": 14 * U, "branches": (20 * U, 32 * U),
        "in": ("n", 1.04, 60, 10 * U, 0.15), "load": ("p", 1.04, 26.4, 10 * U, 0.15),
        "nc": ("n", 0.52, 10, 10 * U, 0.15), "pc": ("p", 0.52, 20, 10 * U, 0.15),
        "tail": ("n", 2.08, 50, 20 * U, 0.15), "g2": ("n", 1.04, 8, 32 * U, 0.6),
        "l2": ("p", 1.04, 37.5, 32 * U, 0.6)},
    "B2. Telescopic, PMOS second stage": {
        "kind": "tele", "bias": 14 * U, "branches": (20 * U, 32 * U),
        "in": ("n", 1.04, 60, 10 * U, 0.15), "load": ("p", 1.04, 26.4, 10 * U, 0.15),
        "nc": ("n", 0.52, 10, 10 * U, 0.15), "pc": ("p", 0.52, 20, 10 * U, 0.15),
        "tail": ("n", 2.08, 50, 20 * U, 0.15), "g2": ("p", 1.04, 84, 32 * U, 0.6),
        "l2": ("n", 2.08, 32, 32 * U, 0.6)},
    "C. Folded cascode first stage": {
        "kind": "folded", "bias": 17 * U, "branches": (21 * U, 21 * U, 32 * U),
        "in": ("n", 1.04, 60, 10 * U, 0.6), "load": ("p", 1.04, 26.4, 21 * U, 0.15),
        "nc": ("n", 0.52, 10, 11 * U, 0.15), "pc": ("p", 0.52, 20, 11 * U, 0.6),
        "mirror": ("n", 2.08, 10, 11 * U, 0.15),
        "tail": ("n", 2.08, 50, 20 * U, 0.3), "g2": ("n", 1.04, 8, 32 * U, 0.6),
        "l2": ("p", 1.04, 37.5, 32 * U, 0.6)},
}


def interp(x, xs, ys):
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return ys[-1]


def device(data, spec, corner, temp) -> dict:
    """gm, gds, Vgs at the device's current, linear in ln(Id) between swept
    |Vgs| and in ln(gds) between swept |Vds|."""
    pol, l, w, i, vds = spec
    j = i / (w / bench.W_UM)  # current the 10 um device needs for the same density
    at = []
    for v in VDS_POINTS:
        rows = [data[(pol, l, corner, temp, v, 0.0, g)] for g in bench.VGS]
        ids = [r["ids"] for r in rows]
        x = [math.log(a) for a in ids]
        if j > ids[-1]:
            raise SystemExit(f"{pol} L={l} {corner} {temp}: current density above the sweep")
        if j < ids[0]:
            # Weak inversion below the first swept point: gm/Id and gds/Id held,
            # Vgs continued on the exponential.
            k = j / ids[0]
            at.append({"gm": rows[0]["gm"] * k, "gds": rows[0]["gds"] * k,
                       "vgs": bench.VGS[0] + math.log(k) * (bench.VGS[1] - bench.VGS[0])
                       / (x[1] - x[0])})
            EXTRAPOLATED.add((pol, l, corner, temp))
            continue
        at.append({"gm": interp(math.log(j), x, [r["gm"] for r in rows]),
                   "gds": interp(math.log(j), x, [r["gds"] for r in rows]),
                   "vgs": interp(math.log(j), x, list(bench.VGS))})
    scale = w / bench.W_UM
    return {"gm": interp(vds, VDS_POINTS, [a["gm"] for a in at]) * scale,
            "gds": math.exp(interp(vds, VDS_POINTS, [math.log(a["gds"]) for a in at])) * scale,
            "vgs": interp(vds, VDS_POINTS, [a["vgs"] for a in at]),
            "gmid": interp(vds, VDS_POINTS, [a["gm"] for a in at]) / j, "i": i}


def sigma_pair(spec):
    pol, l, w, *_ = spec
    return math.sqrt(2) * A_VT[pol] / math.sqrt(w * l)


def supply_gain(h, g2, l2, pol) -> float:
    """|Avdd| of a cascoded option whose first-stage output moves ``h`` volts
    per volt of VDD, for a second-stage gain device of polarity ``pol``."""
    total = g2["gds"] + l2["gds"]
    if pol == "p":
        # g2's source is on VDD: it is driven by 1 - h and conducts through gds.
        return ((1 - h) * g2["gm"] + g2["gds"]) / total
    # g2 is on ground: h is amplified, and the PMOS source l2 feeds through.
    return (h * g2["gm"] + l2["gds"]) / total


def estimate(data, o, corner, temp) -> dict:
    d = {k: device(data, v, corner, temp) for k, v in o.items() if isinstance(v, tuple)
         and k != "branches"}
    n, p, t = d["in"], d["load"], d["tail"]
    a2 = d["g2"]["gm"] / (d["g2"]["gds"] + d["l2"]["gds"])
    mirror = "load"
    if o["kind"] == "simple":
        r1 = 1 / (n["gds"] + p["gds"])
        # d2 follows VDD through the diode except for gds(in)/gm(load).
        share = d["g2"]["gds"] / (d["g2"]["gds"] + d["l2"]["gds"])
        avdd = n["gds"] / p["gm"] * a2 + share
    else:
        nc, pc = d["nc"], d["pc"]
        if o["kind"] == "tele":
            rn = nc["gm"] / nc["gds"] / n["gds"]
            rp = pc["gm"] / pc["gds"] / p["gds"]
        else:
            mirror = "mirror"
            rn = nc["gm"] / nc["gds"] / d["mirror"]["gds"]
            rp = pc["gm"] / pc["gds"] / (n["gds"] + p["gds"])
        r1 = rn * rp / (rn + rp)
        # PMOS gates follow VDD: the PMOS side injects vdd/Rp into the first
        # stage output; no cancellation through the mirror is credited.
        avdd = supply_gain(r1 / rp, d["g2"], d["l2"], o["g2"][0])
    a1 = n["gm"] * r1
    gain = a1 * a2
    md = d[mirror]
    sig = math.hypot(n["gmid"] * sigma_pair(o["in"]), md["gmid"] * sigma_pair(o[mirror]))
    # A mirror diode of conductance gm leaves 1/(gm R1) of the common-mode
    # current uncancelled at the first-stage output.
    sys_err = 1 / (md["gm"] * r1)
    acm_over_ad = t["gds"] / (2 * n["gm"]) * (sys_err + 3 * sig)

    def vmin(x):
        return max(VDS_MIN, 2 / x["gmid"])

    low = n["vgs"] + vmin(t)
    if o["kind"] == "simple":
        high = VDD - p["vgs"] - vmin(n) + n["vgs"]
    elif o["kind"] == "tele":
        # The first-stage output drives g2. Its source is at ground for
        # NMOS and at VDD for PMOS. The lookup returns |Vgs| in both cases.
        gate = d["g2"]["vgs"]
        if o["g2"][0] == "p":
            gate = VDD - gate
        high = gate - vmin(d["nc"]) - vmin(n) + n["vgs"]
    else:
        high = VDD - vmin(p) - vmin(n) + n["vgs"]
    return {"gain": 20 * math.log10(gain), "cmrr": -20 * math.log10(acm_over_ad),
            "psrr": 20 * math.log10(gain / avdd), "low": low, "high": high,
            "idd": (o["bias"] + sum(o["branches"])) * 1e6, "dev": d}


def main(record_id: str) -> None:
    data = run.load(record_id)
    out = [f"# Topology estimates from gm/ID record {record_id}", "",
           "Characterisation for issue #4. First-order hand formulas on measured device data; "
           "no circuit was simulated here. Figures are for comparing options.", "",
           "## Method", "",
           f"- Each device is read at its current density and assumed |Vds| (VDD = {VDD} V), "
           "Vsb = 0 (body effect of cascodes and pairs neglected).",
           "- Gain: A = gm(in)·R1·gm(g2)/(gds(g2)+gds(l2)). R1 = ro(in)‖ro(load); telescopic "
           "gm(nc)ro(nc)ro(in) ‖ gm(pc)ro(pc)ro(load); folded gm(nc)ro(nc)ro(mirror) ‖ "
           "gm(pc)ro(pc)(ro(in)‖ro(load)).",
           "- CMRR with mismatch, **mean + 3σ** form: |Acm/Ad| = gds(tail)/(2 gm(in)) · "
           "(1/(gm(mirror)·R1) + 3σ), σ² = (gm/Id·σΔVth)² of the input pair plus that "
           "of the mirror pair; σΔVth = √2·A/√(WL), A = 3.9 (NMOS), 2.2 (PMOS) mV·µm from the "
           "pinned PDK's `sg13g2_moslv_mismatch.lib` (confirmed by `input-pair-offset` record "
           "20261229-010638-62c85ec). β and gds mismatch are not included.",
           "- PSRR+ (DC): A / |Avdd|. Present circuit: Avdd = gds(in)/gm(load)·A2 + "
           "gds(g2)/(gds(g2)+gds(l2)). Cascoded, with h = R1/Rp: NMOS second stage Avdd = "
           "(h·gm(g2) + gds(l2))/(gds(g2)+gds(l2)); PMOS second stage (B2) Avdd = "
           "((1−h)·gm(g2) + gds(g2))/(gds(g2)+gds(l2)). Terms added without cancellation. "
           "Bias current ideal.",
           f"- Input range: low = Vgs(in) + Vmin(tail); high = VDD − Vsg(load) − Vmin(in) + "
           f"Vgs(in) (present), Vgs(g2) − Vmin(nc) − Vmin(in) + Vgs(in) (telescopic, NMOS second stage), "
           f"VDD − Vsg(g2) − Vmin(nc) − Vmin(in) + Vgs(in) (B2), "
           f"VDD − Vmin(load) − Vmin(in) + Vgs(in) (folded); Vmin = max({VDS_MIN} V, 2/(gm/Id)). "
           f"Range quoted is the intersection over all 15 points; mid-supply is {VCM:g} V.",
           "- Supply current: sum of branch and bias currents (a design input, not a result).", "",
           "## Results", "",
           "| Option | gain dB tt27 | gain dB worst (at) | CMRR dB tt27 | CMRR dB worst (at) | "
           "PSRR+ dB tt27 | PSRR+ dB worst (at) | input range at 1.08 V | supply µA |",
           "|---|---|---|---|---|---|---|---|---|"]
    details = []
    for name, o in OPTIONS.items():
        res = {(c, t): estimate(data, o, c, t) for c in CORNERS for t in TEMPS}
        typ = res[("tt", 27.0)]
        cells = [name]
        for key in ("gain", "cmrr", "psrr"):
            w = min(res, key=lambda k: res[k][key])
            cells += [f"{typ[key]:.1f}", f"{res[w][key]:.1f} ({w[0]} {w[1]:g})"]
        low = max(r["low"] for r in res.values())
        high = min(r["high"] for r in res.values())
        cells += [f"{low:.2f} to {high:.2f} V" if high > low else
                  f"none ({low:.2f} > {high:.2f})", f"{typ['idd']:.0f}"]
        out.append("| " + " | ".join(cells) + " |")
        worst = min(res, key=lambda k: res[k]["gain"])
        details += ["", f"### {name}", "",
                    "| role | device | L µm | W µm | I µA | Vds V | " + " | ".join(
                        f"{h} {tag}" for tag in ("tt 27", f"{worst[0]} {worst[1]:g}")
                        for h in ("gm µS", "gds µS", "Vgs V")) + " |",
                    "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for role, spec in o.items():
            if not isinstance(spec, tuple) or role == "branches":
                continue
            pol, l, w, i, vds = spec
            cells = [role, pol.upper() + "MOS", f"{l:g}", f"{w:g}", f"{i * 1e6:g}", f"{vds:g}"]
            for r in (typ, res[worst]):
                q = r["dev"][role]
                cells += [f"{q['gm'] * 1e6:.1f}", f"{q['gds'] * 1e6:.3f}", f"{q['vgs']:.3f}"]
            details.append("| " + " | ".join(cells) + " |")
    if EXTRAPOLATED:
        out += ["", "Below the first swept |Vgs| (0.11 V) the device is extrapolated in weak "
                "inversion (gm/Id and gds/Id held): " + "; ".join(sorted(
                    f"{p.upper()}MOS L={l:g} {c} {t:g} °C" for p, l, c, t in EXTRAPOLATED)) + "."]
    out += ["", "## Inputs", "",
            "Roles: in = input pair, load = PMOS load or current source, nc/pc = cascodes, "
            "mirror = NMOS mirror of the folded stage, tail, g2/l2 = second-stage gain device "
            "and its current source. Second detail column set is the lowest-gain point."]
    out += details
    path = HERE / "records" / f"{record_id}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out[:out.index("## Inputs")]))


if __name__ == "__main__":
    main(sys.argv[1])
