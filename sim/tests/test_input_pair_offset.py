"""Stored samples are verified, and finished records are left alone.

    cd sim && python3 -m unittest discover -s tests
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "input_pair_offset_run",
    Path(__file__).resolve().parent.parent / "input-pair-offset" / "run.py")
run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run)

NAMES = ["res_a", "vos_a"]


def rows(n, res=0.0, vos=1e-3):
    return [{"res_a": res, "vos_a": vos} for _ in range(n)]


class StoredSamples(unittest.TestCase):
    def test_truncated_reordered_or_non_finite_csv_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.csv"
            run.write_csv(path, rows(3))
            self.assertEqual(run.read_csv(path, NAMES, 3), rows(3))
            self.assertEqual(list(Path(tmp).iterdir()), [path])
            good = path.read_text()
            lines = good.splitlines(keepends=True)
            for bad in ("".join(lines[:-1]), good[:-3], "",
                        "".join([lines[0], lines[2], lines[1], lines[3]]),
                        good.replace("1.00000000e-03", "nan", 1),
                        good.replace("vos_a", "vos_b")):
                path.write_text(bad)
                with self.assertRaises(SystemExit):
                    run.read_csv(path, NAMES, 3)

    def test_an_unbalanced_sample_in_any_run_is_refused(self):
        good = {"on": {"tt": rows(2)}}
        run.check_loop(good)
        for bad in (rows(1, res=1e-2), rows(1, vos=0.2)):
            with self.assertRaises(SystemExit):
                run.check_loop({**good, "corner": {"ss": bad}})


class FinalizedEvidence(unittest.TestCase):
    def test_a_finished_record_is_not_resumed_or_rewritten(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run, "HERE", Path(tmp)):
            (Path(tmp) / "corners" / "done").mkdir(parents=True)
            record = run.record_path("done")
            record.parent.mkdir()
            record.write_text("original")
            with self.assertRaises(SystemExit):
                run.simulate("done")
            with mock.patch.object(run, "render", return_value="original"):
                self.assertEqual(run.make_report("done"), record)
            with mock.patch.object(run, "render", return_value="different"):
                with self.assertRaises(SystemExit):
                    run.make_report("done")
            self.assertEqual(record.read_text(), "original")


if __name__ == "__main__":
    unittest.main()
