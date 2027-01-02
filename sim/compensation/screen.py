"""Reproduce DR-0005's candidate screen with five klt sim requests per design.

Run python3 compensation/screen.py from sim/ for the original 40 sizes.
Add --slew to compare the old and current input pairs at the same sizes.
Only the full grid can qualify a design.
"""

import argparse
import csv
import itertools
import re
import sys
from pathlib import Path

import bench
import run

SIZES = list(itertools.product(range(45, 53), range(26, 31)))
BASELINE = bench.HERE / "corners" / "20270101-214034-1627ead"
SLEW_SIZES = [(49, 28), (38, 28), (38, 37), (38, 37.5), (38, 38), (38, 39)]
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


def measure(kind: str, point: tuple, pdk, work: Path, *, source=BASELINE, sizes=SIZES) -> dict:
    mos, res, vdd, temp, scale = point
    # klt zips parameter arrays, so give it one entry per pair.
    corners = {"process": [bench.process(mos, res)], "supply_v": {"vdd": [vdd]},
               "temperature_c": [temp], "params": {"ccscale": [scale] * len(sizes),
               "side": [s for s, _ in sizes], "rlen": [l for _, l in sizes]}}
    lines = (source / f"{kind}.spice").read_text().splitlines()
    envelope = run.submit(kind, pdk, work, lines=sized(lines), corners=corners)
    result = run.parse(envelope, [m["name"] for m in bench.measurements()[kind]],
                       wanted={(point, s, l) for s, l in sizes},
                       key_of=lambda c: (run.point_key(c), c["params"]["side"], c["params"]["rlen"]))
    if result["bad"]:
        raise SystemExit(f"{kind}: incomplete screen: {result['bad']}")
    data = {}
    for (_, side, length), m in result["good"].items():
        try:
            r = run.derive(kind, m)
        except ValueError as exc:
            raise SystemExit(f"{kind} {point} {side}/{length}: {exc}") from exc
        data[side, length] = r[{"ac": "pm", "follower": "follower_pm", "slew": "sr"}[kind]]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slew", action="store_true", help="compare input pairs for issue #37")
    args = parser.parse_args()
    pdk = run.find_pdk()
    pdk.check_osdi()
    sources = [BASELINE]
    sizes = SIZES
    if args.slew:
        run.checked_bench(bench.TB)
        sources.append(bench.TB)
        sizes = SLEW_SIZES
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow((["source"] if args.slew else []) +
                    ["side_um", "length_um", "hot_ac_deg", "hot_follower_deg",
                     "cold_ac_deg", "cold_follower_deg", "slew_V_us", "eligible"])
    for source in sources:
        work = bench.HERE / "_build" / "screen" / source.name
        columns = [measure(kind, point, pdk, work / label, source=source, sizes=sizes)
                   for label, point in (("hot", HOT), ("cold", COLD))
                   for kind in ("ac", "follower")]
        slew = measure("slew", SLOW, pdk, work / "slow", source=source, sizes=sizes)
        for size in sorted(sizes, key=slew.get, reverse=True):
            margins = [c[size] for c in columns]
            writer.writerow(([source.name] if args.slew else []) +
                            [*size, *margins, slew[size], min(margins) >= run.PM_TARGET_DEG])


if __name__ == "__main__":
    main()
