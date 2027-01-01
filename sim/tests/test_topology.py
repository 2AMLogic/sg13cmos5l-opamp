"""Check topology input ranges against the issue #4 gm/ID sweep."""

import sys
import unittest
from pathlib import Path
from unittest import mock


class TopologyRanges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Other benches also import their local bench.py and run.py by name.
        # Give the estimator its own imports and restore discovery's modules.
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
            sys.modules.pop("bench", None)
            sys.modules.pop("run", None)
            from topology import estimate

        cls.estimator = estimate
        cls.data = estimate.run.load("20261229-054725-538806b")

    def test_telescopic_input_range_at_low_supply(self):
        estimate = self.estimator
        for name in ("B. Telescopic cascode first stage", "B2. Telescopic, PMOS second stage"):
            option = estimate.OPTIONS[name]
            with self.subTest(option=name):
                points = [estimate.estimate(self.data, option, corner, temp)
                          for corner in estimate.CORNERS for temp in estimate.TEMPS]
                low = max(point["low"] for point in points)
                high = min(point["high"] for point in points)
                self.assertAlmostEqual(low, 0.40, places=2)
                if option["g2"][0] == "p":
                    self.assertAlmostEqual(high, 0.55, places=2)
                    self.assertLess(low, estimate.VCM)
                    self.assertLess(estimate.VCM, high)
                else:
                    self.assertAlmostEqual(high, 0.12, places=2)
                    self.assertLess(high, low)

    def test_supply_gain_follows_the_second_stage_polarity(self):
        g2, l2 = {"gm": 100.0, "gds": 2.0}, {"gds": 3.0}
        gain = self.estimator.supply_gain
        self.assertAlmostEqual(gain(0.25, g2, l2, "n"), (0.25 * 100 + 3) / 5)
        self.assertAlmostEqual(gain(0.25, g2, l2, "p"), (0.75 * 100 + 2) / 5)

    def test_b2_supply_rejection(self):
        estimate = self.estimator
        option = estimate.OPTIONS["B2. Telescopic, PMOS second stage"]
        psrr = {(c, t): estimate.estimate(self.data, option, c, t)["psrr"]
                for c in estimate.CORNERS for t in estimate.TEMPS}
        self.assertAlmostEqual(psrr[("tt", 27.0)], 50.92, places=2)
        self.assertEqual(min(psrr, key=psrr.get), ("ff", 125.0))
        self.assertAlmostEqual(psrr[("ff", 125.0)], 43.76, places=2)

    def test_decision_record_compares_grid_intersections(self):
        estimate = self.estimator
        ranges = []
        for name in ("A2. Present circuit, L = 2.08 um", "C. Folded cascode first stage"):
            option = estimate.OPTIONS[name]
            points = [estimate.estimate(self.data, option, corner, temp)
                      for corner in estimate.CORNERS for temp in estimate.TEMPS]
            ranges.append((max(point["low"] for point in points),
                           min(point["high"] for point in points)))
        (a2_low, a2_high), (c_low, c_high) = ranges
        span_gain = (c_high - c_low) - (a2_high - a2_low)
        upper_gain = c_high - a2_high

        record = (Path(__file__).resolve().parents[2]
                  / "spec/decision-records/0003-amplifier-topology.md")
        text = " ".join(record.read_text(encoding="utf-8").split())
        for claim in (f"{span_gain:.2f} V more estimated input span",
                      f"{upper_gain:.2f} V higher upper limit"):
            self.assertTrue(claim in text, f"DR-0003 should report {claim!r}")
