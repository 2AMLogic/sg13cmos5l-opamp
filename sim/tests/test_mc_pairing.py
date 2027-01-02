"""Mismatch rejection must compare responses of one amplifier (issue #4).

    cd sim && python3 -m unittest discover -s tests
"""

import gzip
import json
import math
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

    def test_even_sample_median_averages_the_central_ratios(self):
        median_db, _ = self.mc.bound_db([0.4, 0.1, 0.3, 0.2])
        self.assertAlmostEqual(median_db, -20 * math.log10(0.25))

    def test_published_bounds_recompute_from_paired_samples(self):
        record = "mc-20261231-060403-68e6d04"
        raw = json.loads(gzip.decompress(
            (DC_GAIN / "corners" / record / "samples.json.gz").read_bytes()))
        data = [self.mc.pair(runs) for runs in raw.values()]
        for response, published in (("ac", 55.37), ("av", 59.97)):
            worst = min(self.mc.bound_db([x[f"{response}_{s}"] / x[f"ad_{s}"] for x in rows])[1]
                        for rows in data for s in self.mc.bench.SUPPLIES)
            self.assertAlmostEqual(worst, published, places=2)

    def test_revised_bias_has_200_paired_samples_at_each_point(self):
        for record, cm, ps in (("mc-20270101-142834-73331cd", 55.28, 55.38),
                               ("mc-20270101-233219-28e14bf", 51.18, 51.49)):
            with self.subTest(record=record):
                raw = json.loads(gzip.decompress(
                    (DC_GAIN / "corners" / record / "samples.json.gz").read_bytes()))
                self.assertEqual(set(raw), {f"{p}@{t}" for p in ("tt", "ss", "ff")
                                            for t in (-40, 27, 125)})
                data = {key: self.mc.pair(runs) for key, runs in raw.items()}
                self.assertEqual({len(rows) for rows in data.values()}, {200})
                _, _, (cmrr, psrr) = self.mc.summarize(data)
                self.assertAlmostEqual(cmrr, cm, places=2)
                self.assertAlmostEqual(psrr, ps, places=2)

    def test_mismatch_requests_replay_the_resized_pair_from_the_archive(self):
        archive = DC_GAIN / "corners" / "mc-20270101-233219-28e14bf"
        for e in self.mc.RESPONSE:
            deck = archive / f"deck_{e}.spice"
            self.assertEqual(deck.read_text().splitlines(), self.mc.deck(e))
            for t in self.mc.TEMPS:
                request = json.loads((archive / f"t{t:g}_{e}.request.json").read_text())
                wrapper = archive / request["netlist"]
                self.assertEqual(wrapper.parent, archive)
                self.assertIn(f'.include "{deck.name}"', wrapper.read_text().splitlines())
                self.assertTrue(all(not Path(p).is_absolute()
                                    for p in request["options"]["osdi_preload"]))


if __name__ == "__main__":
    unittest.main()
