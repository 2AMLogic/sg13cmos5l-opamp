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
