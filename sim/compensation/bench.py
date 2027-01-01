#!/usr/bin/env python3
"""Writes the decks and ``klt sim`` requests of the compensation bench (issue #6).

    cd sim && python3 compensation/bench.py

The amplifier is design/netlist/opamp_fc.spice, copied into each deck with one
edit: the multiplier of the compensation capacitor becomes ``{ccscale}``, the
0.80 / 1.00 / 1.20 sweep that DR-0002 sets (``m`` scales every element of the
model by the same factor). Each request is one amplifier per deck over

    5 MOS corners x 3 resistor corners   (15 ``corners.process`` entries)
    x 3 supplies                         (``corners.supply_v``, source ``vdd``)
    x 3 temperatures
    x 3 capacitor scales                 (``corners.params``, ``ccscale``)

so a grid point is one ngspice run, and a point that does not converge is
reported as that point. VCM = VDD/2 comes from an ideal divider of the swept
supply; CL = 2 pF; 10 uA external bias current.

    ac     loop closed at DC through 1 GH, inverting input through 1 F to AC
           ground: DC gain, unity-gain frequency, phase margin, every MOS
           operating point, and the resistance and capacitance of reference
           copies of Rz and Cc. The output does not drive the input gate at AC.
    follower   loop gain including the inverting input load, by double injection.
    slew   the same loop (open at these time scales), both inputs stepped in
           antiphase by 0.3 V so the input common mode does not move; dV/dt of
           each full-swing edge over VDD/2 +- 0.15 V.
    step   unity-gain follower, 100 mV step about VDD/2, both directions.
"""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent.parent / "design" / "netlist" / "opamp_fc.spice"
TB = HERE / "testbench"
MODELS = "libs.tech/ngspice/models"
OSDI = ("psp103", "psp103_nqs", "r3_cmc", "cap_cmomi", "cap_cmomf")

MOS = ("tt", "ss", "ff", "sf", "fs")
RES = ("typ", "bcs", "wcs")
SUPPLIES = (1.08, 1.2, 1.32)
TEMPS = (-40, 27, 125)
SCALES = (0.8, 1.0, 1.2)
IBIAS = 10e-6
CL = 2e-12

#: ac dec 50 1 1e9: index 0 is 1 Hz, index 300 is 1 MHz.
AC_ARGS, K_1MHZ, F_1MHZ = "dec 50 1 1e9", 300, 1e6

#: Slew: +-0.3 V per input, edges at 0.2 / 1.2 / 2.2 us, window VDD/2 +- 0.15 V
#: and an inner window of half that as a check that the ramp is straight.
SLEW_DRIVE, SLEW_WINDOW, SLEW_INNER = 0.3, 0.15, 0.075
SLEW_ARGS = "1n 3.2u 0 1n"

#: Step: VDD/2 - 50 mV to VDD/2 + 50 mV at 0.2 us and back at 1.7 us, on a
#: uniform 0.5 ns grid (``linearize``), so a sample index is a time.
STEP_V, STEP_TSTEP, STEP_T1, STEP_T2, STEP_STOP = 0.1, 0.5e-9, 0.2e-6, 1.7e-6, 3.2e-6
STEP_ARGS = "0.5n 3.2u 0 0.5n"
#: Settling band, as a fraction of the step (DR-0005, set before the run).
SETTLE_BAND = 0.01

DEVICES = {"m1": "n", "m2": "n", "m5": "n", "m3": "p", "m4": "p", "m3c": "p", "m4c": "p",
           "m7c": "n", "m8c": "n", "m7": "n", "m8": "n", "m10": "p", "m9": "n",
           "mb1": "n", "mb2": "n", "mbp": "p", "mb3": "n", "mbpc": "p"}
#: PMOS devices whose drain current comes from VDD (ibias is added separately).
FROM_VDD = ("m3", "m4", "m10", "mbp", "mbpc")
MODEL = {"n": "sg13_lv_nmos", "p": "sg13_lv_pmos"}


def cards() -> list[str]:
    return [line for line in NETLIST.read_text().splitlines()
            if not line.startswith("*") and line.strip()]


def card(name: str) -> list[str]:
    """The fields of the one instance card called ``name``."""
    found = [line.split() for line in cards() if line.split()[0] == name]
    if len(found) != 1:
        raise SystemExit(f"{NETLIST.name}: expected one {name} card, found {len(found)}")
    return found[0]


def compensation() -> tuple[list[str], list[str]]:
    """``(XCc fields, XRz fields)``, refused unless they are the DR-0002
    capacitor in its orientation and a PDK resistor whose body is the ``vss``
    port."""
    cc, rz = card("XCc"), card("XRz")
    if cc[3] != "cap_cmomi" or cc[2] != "out" or "m=1" not in cc:
        raise SystemExit(f"XCc must be cap_cmomi with MINUS on out and m=1: {' '.join(cc)}")
    if rz[4] not in ("rppd", "rhigh", "rsil") or rz[3] != "vss":
        raise SystemExit(f"XRz must be a PDK resistor with its body on vss: {' '.join(rz)}")
    if {cc[1], cc[2]} & {rz[1], rz[2]} != {"zc"} or "o1" not in rz[1:3]:
        raise SystemExit("Rz and Cc must be in series from o1 through zc to out")
    return cc, rz


def amplifier() -> list[str]:
    """The netlist with the capacitor multiplier swept by ``ccscale``."""
    cc, _ = compensation()
    out = []
    for line in cards():
        if line.split()[0] == "XCc":
            line = " ".join("m={ccscale}" if f == "m=1" else f for f in cc)
        out.append(line)
    return out


def references() -> list[str]:
    """Stand-alone copies of Cc and Rz, so each run reports the capacitance
    and resistance it simulated. Each is driven with 1 V AC across it."""
    cc, rz = compensation()
    return [
        "Vcref cra 0 dc 0 ac 1",
        " ".join(["Xcref", "cra", "0", *("m={ccscale}" if f == "m=1" else f for f in cc[3:])]),
        "Vrref rra 0 dc 0 ac 1",
        " ".join(["Xrref", "rra", "0", "0", *rz[4:]]),
    ]


def common() -> list[str]:
    return [
        ".param ccscale=1",
        *amplifier(),
        "Vdd vdd 0 dc 1.2",
        "Emid mid 0 vdd 0 0.5",
        f"Ib vdd ib dc {IBIAS:g}",
        f"CL out 0 {CL:g}",
        # The output relative to VDD/2, so thresholds do not depend on the supply.
        "Eoc oc 0 out mid 1",
    ]


def pwl(levels: list[float], times: list[float], edge: float = 1e-9) -> str:
    """Hold ``levels[i]`` until ``times[i]``, then move in ``edge`` seconds."""
    points = [f"0 {levels[0]:g}"]
    for t, before, after in zip(times, levels, levels[1:]):
        points += [f"{t:g} {before:g}", f"{t + edge:g} {after:g}"]
    return "pwl(" + " ".join(points) + ")"


SLEW_EDGES = [0.2e-6, 1.2e-6, 2.2e-6]
#: The cap_cmomi model has series inductance. Trapezoidal integration rings on
#: it and some points then take 30 times longer. At the one point compared,
#: Gear gave the same edge times to within 0.01 %.
GEAR = ".options method=gear"


def decks() -> dict[str, list[str]]:
    d = SLEW_DRIVE
    return {
        "ac": ["* compensation bench, loop gain -- GENERATED by bench.py, do not edit",
               *common(),
               "Vin inp mid dc 0 ac 1",
               "Xdut vdd 0 inn inp out ib opamp_fc",
               "Lfb out inn 1g",
               "Cfb inn 0 1",
               ".nodeset v(out)=0.6 v(inn)=0.6",
               *references()],
        # klt's tian.series_injection convention: positive terminal at the
        # driver, inject current into the load. Both injections are zero at DC.
        "follower": ["* compensation bench, follower loop -- GENERATED by bench.py, do not edit",
                     *common(),
                     "Xdut vdd 0 inn mid out ib opamp_fc",
                     "Vinj out inn dc 0 ac 1",
                     "Iinj 0 inn dc 0 ac 0",
                     ".nodeset v(out)=0.6 v(inn)=0.6"],
        "slew": ["* compensation bench, slew -- GENERATED by bench.py, do not edit",
                 GEAR,
                 *common(),
                 f"Vin inp mid dc 0 {pwl([0, -d, d, -d], SLEW_EDGES)}",
                 f"Vinj nstep 0 dc 0 {pwl([0, d, -d, d], SLEW_EDGES)}",
                 "Xdut vdd 0 inn inp out ib opamp_fc",
                 "Lfb out inn 1e18",
                 "Cinj inn nstep 1u",
                 ".nodeset v(out)=0.6 v(inn)=0.6"],
        "step": ["* compensation bench, unity-gain step -- GENERATED by bench.py, do not edit",
                 GEAR,
                 *common(),
                 f"Vin inp mid dc {-STEP_V / 2:g} "
                 f"{pwl([-STEP_V / 2, STEP_V / 2, -STEP_V / 2], [STEP_T1, STEP_T2])}",
                 "Xdut vdd 0 out inp out ib opamp_fc",
                 ".nodeset v(out)=0.6"],
    }


def op(dev: str, name: str) -> str:
    return f"@n.xdut.x{dev}.n{MODEL[DEVICES[dev]]}[{name}]"


def index(t: float) -> int:
    k = round(t / STEP_TSTEP)
    if abs(k * STEP_TSTEP - t) > 1e-15:
        raise SystemExit(f"{t} s is not on the {STEP_TSTEP} s grid")
    return k


def measurements() -> dict[str, list[dict]]:
    w, wi = SLEW_WINDOW, SLEW_INNER
    ac = [
        {"name": "a0_db", "expr": "vdb(out)[0]"},
        # |A| x f at 100 kHz (index 250), on the -20 dB/decade slope.
        {"name": "gbw_100k", "expr": "vm(out)[250]*1e5"},
        {"name": "ugf", "spice": ".meas ac ugf when vdb(out)=0 fall=1"},
        {"name": "ugf_last", "spice": ".meas ac ugf_last when vdb(out)=0 fall=last"},
        {"name": "ph_ugf", "spice": ".meas ac ph_ugf find vp(out) when vdb(out)=0 fall=1"},
        {"name": "c_ref", "expr": f"-imag(i(vcref))[{K_1MHZ}]/(2*pi*{F_1MHZ:g})"},
        {"name": "r_ref", "expr": "1/real(0-i(vrref))[0]"},
        *({"name": f"{q}_{dev}", "expr": op(dev, q)}
          for dev in DEVICES for q in ("vds", "vdss", "ids")),
    ]
    slew = [
        {"name": "t_rise", "spice": f".meas tran t_rise trig v(oc) val={-w:g} rise=1 "
                                    f"targ v(oc) val={w:g} rise=1"},
        {"name": "t_fall", "spice": f".meas tran t_fall trig v(oc) val={w:g} fall=1 "
                                    f"targ v(oc) val={-w:g} fall=2"},
        {"name": "t_rise_in", "spice": f".meas tran t_rise_in trig v(oc) val={-wi:g} rise=1 "
                                       f"targ v(oc) val={wi:g} rise=1"},
        {"name": "t_fall_in", "spice": f".meas tran t_fall_in trig v(oc) val={wi:g} fall=1 "
                                       f"targ v(oc) val={-wi:g} fall=2"},
    ]
    k1, k2, kend = index(STEP_T1), index(STEP_T2), index(STEP_STOP)
    band = SETTLE_BAND * STEP_V
    step = [
        {"name": "v_lo0", "expr": f"v(oc)[{k1}]"},
        {"name": "v_hi", "expr": f"v(oc)[{k2}]"},
        {"name": "v_lo1", "expr": f"v(oc)[{kend}]"},
        {"name": "v_max", "expr": "vecmax(v(oc))"},
        {"name": "v_min", "expr": "vecmin(v(oc))"},
        # The last time the output is outside the band about the level it
        # settles to; the samples before each edge are outside it too, so the
        # maximum is never empty.
        {"name": "t_out_rise", "expr": f"vecmax(time*(abs(v(oc)-v_hi) gt {band:g})"
                                       f"*(time le {STEP_T2:g}))"},
        {"name": "t_out_fall", "expr": f"vecmax(time*(abs(v(oc)-v_lo1) gt {band:g}))"},
        # Residual slope over the last 100 ns of each half, as a settled check.
        {"name": "v_hi_early", "expr": f"v(oc)[{k2 - index(100e-9)}]"},
        {"name": "v_lo1_early", "expr": f"v(oc)[{kend - index(100e-9)}]"},
    ]
    follower = [
        {"name": metric, "tian": {
            "voltage_pass": "voltage", "current_pass": "current",
            "series_injection": {"load_node": "inn", "source": "vinj"},
            "metric": metric}}
        for metric in ("phase_margin_deg", "unity_crossing_hz", "unity_crossing_count")
    ]
    return {"ac": ac, "follower": follower, "slew": slew, "step": step}


ANALYSES = {
    "ac": {"kind": "ac", "args": AC_ARGS},
    "follower": {"kind": "ac", "args": AC_ARGS, "passes": [
        {"name": "voltage", "alter": [{"target": "Vinj", "value": 1},
                                      {"target": "Iinj", "value": 0}]},
        {"name": "current", "alter": [{"target": "Vinj", "value": 0},
                                      {"target": "Iinj", "value": 1}]},
    ]},
    "slew": {"kind": "tran", "args": SLEW_ARGS},
    "step": {"kind": "tran", "args": STEP_ARGS, "linearize": True},
}
TIMEOUT_S = {"ac": 20, "follower": 20, "slew": 30, "step": 30}


def process(mos: str, res: str) -> dict:
    # cap first: see FAMILIES in harness/corners.py.
    return {"name": f"{mos}_{res}", "sections": [
        {"lib": f"{MODELS}/cornerCAP.lib", "section": "cap_typ"},
        {"lib": f"{MODELS}/cornerMOSlv.lib", "section": f"mos_{mos}"},
        {"lib": f"{MODELS}/cornerRES.lib", "section": f"res_{res}"}]}


def request(kind: str, netlist: str, osdi_dir: Path) -> dict:
    return {
        "engine": "ngspice",
        "netlist": netlist,
        "models": {"pdk": "ihp-sg13cmos5l"},
        "corners": {
            "process": [process(m, r) for m in MOS for r in RES],
            "supply_v": {"vdd": list(SUPPLIES)},
            "temperature_c": list(TEMPS),
            "params": {"ccscale": list(SCALES)},
        },
        "analysis": ANALYSES[kind],
        "measurements": measurements()[kind],
        "options": {
            "timeout_s": TIMEOUT_S[kind],
            "threads_per_worker": 1,
            "keep_artifacts": False,
            "stage_model_inputs": True,
            "osdi_preload": [str(osdi_dir / f"{n}.osdi") for n in OSDI],
        },
    }


def keys() -> list[tuple]:
    """Every grid point: ``(mos, res, vdd, temp, scale)``."""
    return [(m, r, v, float(t), s) for m in MOS for r in RES for v in SUPPLIES
            for t in TEMPS for s in SCALES]


def main():
    TB.mkdir(parents=True, exist_ok=True)
    for kind, lines in decks().items():
        (TB / f"{kind}.spice").write_text("\n".join(lines) + "\n")
    manifest = {kind: {"analysis": ANALYSES[kind], "measurements": m}
                for kind, m in measurements().items()}
    (TB / "measurements.json").write_text(json.dumps(manifest, indent=1) + "\n")


if __name__ == "__main__":
    main()
