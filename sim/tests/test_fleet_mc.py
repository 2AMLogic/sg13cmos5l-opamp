"""A Monte Carlo population is complete or it is refused.

    cd sim && python3 -m unittest discover -s tests
"""

import unittest

from harness.fleet import parse_mc_envelope


def row(index, status="pass", value=1.0):
    return {"process": "tt_mm", "status": status, "monte_carlo": {"sample_index": index},
            "measurements": [{"name": "v", "value": value}]}


class MonteCarloEnvelope(unittest.TestCase):
    def test_samples_are_returned_in_index_order(self):
        out = parse_mc_envelope({"corners": [row(1, value=2.0), row(0)]}, ["v"], 2)
        self.assertEqual(out, {"tt_mm": [{"v": 1.0}, {"v": 2.0}]})

    def test_missing_failed_or_unmeasured_samples_are_refused(self):
        for corners in ([row(0)], [row(0), row(1, status="error")],
                        [row(0), row(1, value=None)], []):
            with self.assertRaises(RuntimeError):
                parse_mc_envelope({"corners": corners}, ["v"], 2)


if __name__ == "__main__":
    unittest.main()
