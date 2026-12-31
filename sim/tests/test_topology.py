"""Check both telescopic second-stage polarities on the issue #4 gm/ID sweep."""

import sys
import unittest
from unittest import mock


class TelescopicRange(unittest.TestCase):
    def test_input_range_at_low_supply(self):
        # Other benches also import their local bench.py and run.py by name.
        # Give the estimator its own imports and restore discovery's modules.
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
            sys.modules.pop("bench", None)
            sys.modules.pop("run", None)
            from topology import estimate

        data = estimate.run.load("20261229-054725-538806b")
        for name in ("B. Telescopic cascode first stage", "B2. Telescopic, PMOS second stage"):
            option = estimate.OPTIONS[name]
            with self.subTest(option=name):
                points = [estimate.estimate(data, option, corner, temp)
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
