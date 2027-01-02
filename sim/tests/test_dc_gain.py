"""Coverage, current accounting and unrounded draft comparisons for issue #34."""

import gzip
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

DC_GAIN = Path(__file__).resolve().parents[1] / "dc-gain"


class DcGain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
            sys.modules.pop("bench", None)
            sys.modules.pop("run", None)
            sys.path.insert(0, str(DC_GAIN))
            import run

        cls.gain = run
        cls.bench = run.bench

    def test_generated_files_cover_the_netlist_and_each_supply_branch_once(self):
        b = self.bench
        self.assertEqual((b.TB / "dcgain.spice").read_text(), "\n".join(b.fragment()) + "\n")
        manifest = json.loads((b.TB / "tb.json").read_text())
        self.assertEqual(manifest, b.manifest())
        mos = {line.split()[0][1:].lower(): line.split() for line in b.amplifier()
               if line.startswith("XM")}
        self.assertEqual(set(b.DEVICES), set(mos))
        self.assertCountEqual(b.FROM_VDD, [d for d, card in mos.items() if card[3] == "vdd"])
        for dev, card in mos.items():
            self.assertEqual(b.MODEL[b.DEVICES[dev]], card[5])
            for s in b.SUPPLIES:
                for quantity in ("vds", "vdss", "ids"):
                    self.assertIn(f"{quantity}_{s}_{dev}", manifest["measure"])

    def test_original_record_includes_mb4_and_reference(self):
        g = self.gain
        path = DC_GAIN / "corners" / g.BASELINE / "measurements.json.gz"
        data = json.loads(gzip.decompress(path.read_bytes()))
        self.assertAlmostEqual(g.gain_db(data["ff@125"], "lo"), 69.21, places=2)
        self.assertAlmostEqual(g.supply_ua(data["ff@125"], "hi", g.OLD_FROM_VDD),
                               113.51, places=2)
        # Every branch contributes once, independent of its sign and multiplicity.
        currents = {f"ids_lo_{d}": -1e-6 for d in self.bench.FROM_VDD}
        self.assertAlmostEqual(g.supply_ua(currents, "lo", self.bench.FROM_VDD),
                               10 + len(currents))

    def test_recorded_minima_recompute_from_all_45_points(self):
        path = DC_GAIN / "corners" / "20270101-142830-73331cd" / "measurements.json.gz"
        raw = json.loads(gzip.decompress(path.read_bytes()))
        self.assertEqual(set(raw), {f"{p}@{t}" for p in ("tt", "ss", "ff", "sf", "fs")
                                    for t in (-40, 27, 125)})
        points = [self.gain.point(m, s) for m in raw.values() for s in ("lo", "nom", "hi")]
        self.assertAlmostEqual(min(p["a0"] for p in points), 79.78, places=2)
        self.assertAlmostEqual(min(p["margin_mv"] for p in points), 17.45, places=2)
        for dev, minimum in {"m7": 21.4182, "m7c": 29.8902, "m8": 21.0493, "m8c": 22.4125}.items():
            self.assertAlmostEqual(min(p["margins"][dev] for p in points), minimum, places=4)

    def test_misses_are_listed_even_if_they_round_up_to_the_target(self):
        g = self.gain
        margins = dict.fromkeys(g.STACKS, g.TARGET_MV)
        row = {"corner": "fs", "temp": 125, "vdd": 1.08, "margins": margins}
        self.assertIn("No misses on either stack.", g.headroom([row]))
        margins.update(m7=9.99999, m8c=-2.0)
        lines = g.headroom([row])
        self.assertIn("| M7 | +10.0000 | fs | 125 | 1.08 | 1 | UNMET |", lines)
        self.assertIn("| M7 | fs | 125 | 1.08 | +9.999990 |", lines)
        self.assertIn("| M8C | fs | 125 | 1.08 | -2.000000 |", lines)
        self.assertIn("BELOW", g.show_gain(59.999))
        self.assertNotIn("BELOW", g.show_gain(60.0))

    def test_headroom_after_resizing_the_input_pair(self):
        path = DC_GAIN / "corners" / "20270101-233209-28e14bf" / "measurements.json.gz"
        raw = json.loads(gzip.decompress(path.read_bytes()))
        self.assertEqual(set(raw), {f"{p}@{t}" for p in ("tt", "ss", "ff", "sf", "fs")
                                    for t in (-40, 27, 125)})
        points = [self.gain.point(m, s) for m in raw.values() for s in self.bench.SUPPLIES]
        self.assertAlmostEqual(min(p["a0"] for p in points), 75.87, places=2)
        self.assertLessEqual(max(p["idd"] for p in points), 119.7)
        for dev, low in {"m7": 23.5678, "m7c": 32.3030, "m8": 22.7577, "m8c": 18.2971}.items():
            self.assertAlmostEqual(min(p["margins"][dev] for p in points), low, places=4)
            self.assertTrue(all(p["margins"][dev] >= 10 for p in points))


if __name__ == "__main__":
    unittest.main()
