"""Reproduce DR-0005's candidate screen with five klt sim requests.

Run python3 compensation/screen.py from sim/. Only the full grid can qualify
a size. These points can disqualify one or bound its worst-case slew.
"""

import csv
import itertools
import re
import sys
from pathlib import Path

import bench
import run

SIZES = list(itertools.product(range(45, 53), range(26, 31)))
HOT = ("ss", "bcs", 1.08, 125, 0.8)
COLD = ("ff", "wcs", 1.32, -40, 0.8)
SLOW = ("ss", "wcs", 1.08, -40, 1.2)


def sized(lines: list[str]) -> list[str]:
    """Sweep the two devices and their reference copies, never a transistor."""
    deck = [lines[0], ".param side=52 rlen=27"]
    for line in lines[1:]:
        if line.startswith(("XCc ", "Xcref ")):
            line, count = re.subn(r"\b([wl])=[\d.]+u\b", r"\1={side*1u}", line)
            if count != 2:
                raise SystemExit(f"cannot sweep capacitor: {line}")
        elif line.startswith(("XRz ", "Xrref ")):
            line, count = re.subn(r"\bl=[\d.]+u\b", "l={rlen*1u}", line)
            if count != 1:
                raise SystemExit(f"cannot sweep resistor: {line}")
        deck.append(line)
    return deck


def measure(kind: str, point: tuple, pdk, work: Path) -> dict:
    mos, res, vdd, temp, scale = point
    # klt zips parameter arrays, so give it one entry per pair.
    corners = {"process": [bench.process(mos, res)], "supply_v": {"vdd": [vdd]},
               "temperature_c": [temp], "params": {"ccscale": [scale] * len(SIZES),
               "side": [s for s, _ in SIZES], "rlen": [l for _, l in SIZES]}}
    envelope = run.submit(kind, pdk, work, lines=sized(bench.decks()[kind]), corners=corners)
    result = run.parse(envelope, [m["name"] for m in bench.measurements()[kind]],
                       wanted={(point, s, l) for s, l in SIZES},
                       key_of=lambda c: (run.point_key(c), c["params"]["side"], c["params"]["rlen"]))
    if result["bad"]:
        raise SystemExit(f"{kind}: incomplete screen: {result['bad']}")
    data = {}
    for (_, side, length), m in result["good"].items():
        r = run.DERIVE[kind](m)
        if not r.get("one_crossing", True) or not r.get("follower_one_crossing", True):
            raise SystemExit(f"{kind} {point} {side}/{length}: expected one crossing")
        data[side, length] = r[{"ac": "pm", "follower": "follower_pm", "slew": "sr"}[kind]]
    return data


def main():
    pdk = run.find_pdk()
    pdk.check_osdi()
    work = bench.HERE / "_build" / "screen"
    columns = [measure(kind, point, pdk, work / label)
               for label, point in (("hot", HOT), ("cold", COLD))
               for kind in ("ac", "follower")]
    slew = measure("slew", SLOW, pdk, work / "slow")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["side_um", "length_um", "hot_ac_deg", "hot_follower_deg",
                     "cold_ac_deg", "cold_follower_deg", "slew_V_us", "eligible"])
    for size in sorted(SIZES, key=slew.get, reverse=True):
        margins = [c[size] for c in columns]
        writer.writerow([*size, *margins, slew[size], min(margins) >= run.PM_TARGET_DEG])


if __name__ == "__main__":
    main()
