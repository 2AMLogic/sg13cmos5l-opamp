import unittest
from types import SimpleNamespace

from harness.corners import CORNERS, PvtPoint
from harness.report import matrix_conformance


class MatrixConformance(unittest.TestCase):
    def test_gaps_keep_first_seen_sign_of_rounded_zero_on_each_axis(self):
        bench = SimpleNamespace(nominal_supply_v=1.2)
        points = [
            PvtPoint(CORNERS["ff"], -1e-7, 1e-7),
            PvtPoint(CORNERS["tt"], 1e-7, -1e-7),
        ]
        for ordered, temp, supply in [
            (points, "-0", "0.00"),
            (points[::-1], "0", "-0.00"),
        ]:
            with self.subTest(first_corner=ordered[0].corner.name):
                report = matrix_conformance(bench, ordered)
                gaps = report["missing"][-1]
                self.assertIn(f"ff/{temp} C/1.08 V", gaps)
                self.assertIn(f"ff/-40 C/{supply} V", gaps)
