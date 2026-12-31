"""Mismatch rejection must compare responses of one amplifier (issue #4).

    cd sim && python3 -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

DC_GAIN = Path(__file__).resolve().parents[1] / "dc-gain"


class Pairing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Other benches also import their local bench.py and run.py by name.
        with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", sys.path.copy()):
            sys.modules.pop("bench", None)
            sys.modules.pop("run", None)
            sys.path.insert(0, str(DC_GAIN))
            import mc

        cls.mc = mc

    def runs(self):
        def rows(value):
            return [{**{f"a_{s}": value + i for s in self.mc.bench.SUPPLIES},
                     "fp_lo_m1": 0.3 + i / 100} for i in range(2)]
        return {"d": rows(1000.0), "c": rows(2.0), "v": rows(5.0)}

    def test_the_decks_differ_only_in_ac_drive(self):
        def strip(e):
            return [line.rsplit(" ac ", 1)[0] for line in self.mc.deck(e)[1:]]
        self.assertEqual(strip("d"), strip("c"))
        self.assertEqual(strip("d"), strip("v"))

    def test_each_response_keeps_its_sample(self):
        row = self.mc.pair(self.runs())[1]
        self.assertEqual((row["ad_lo"], row["ac_lo"], row["av_lo"]), (1001.0, 3.0, 6.0))

    def test_a_different_circuit_is_refused(self):
        runs = self.runs()
        runs["c"].reverse()
        with self.assertRaisesRegex(RuntimeError, "different circuit"):
            self.mc.pair(runs)

    def test_mismatch_off_is_refused(self):
        runs = self.runs()
        for rows in runs.values():
            rows[1]["fp_lo_m1"] = rows[0]["fp_lo_m1"]
        with self.assertRaisesRegex(RuntimeError, "mismatch on"):
            self.mc.pair(runs)


if __name__ == "__main__":
    unittest.main()
