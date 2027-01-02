"""A Monte Carlo population is complete or it is refused.

    cd sim && python3 -m unittest discover -s tests
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from harness.fleet import _submit, parse_mc_envelope, run_mc


def row(index, status="pass", value=1.0):
    return {"process": "tt_mm", "status": status, "monte_carlo": {"sample_index": index},
            "measurements": [{"name": "v", "value": value}]}


class MonteCarloEnvelope(unittest.TestCase):
    def test_archived_request_resolves_local_files_relative_to_itself(self):
        sim = Path(__file__).resolve().parents[1]
        model = sim / "build" / "osdi" / "psp103.osdi"
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            tb = SimpleNamespace(name="test", nominal_supply_v=1.2, params={}, options=(),
                                 analyses=["op"], measure={"v": "v(out)"},
                                 include_path=archive / "deck.spice")
            point = SimpleNamespace(corner=SimpleNamespace(name="tt_mm", sections=()),
                                    temp_c=27, vdd=1.2)
            pdk = SimpleNamespace(variant="test", design_include=None, osdi_files=[model])
            with mock.patch("harness.fleet._submit", return_value={"corners": [row(0)]}):
                run_mc(tb, pdk, [point], 1, 42, Path(tmp) / "work", archive, "trial")
            request = json.loads((archive / "trial.request.json").read_text())
            self.assertEqual(request["netlist"], "trial.spice")
            self.assertEqual(request["options"]["osdi_preload"], [os.path.relpath(model, archive)])
            self.assertIn('.include "deck.spice"', (archive / "trial.spice").read_text())

    def test_wait_for_capacity_only_on_batch(self):
        pdk = SimpleNamespace(path=Path("pdk/test"), variant="test")
        for env, explicit, wait in [("local", None, False), ("batch", None, True),
                                    ("batch", "local", False), ("local", "batch", True)]:
            with self.subTest(env=env, explicit=explicit), mock.patch.dict(
                    os.environ, KLT_SIM_BACKEND=env), mock.patch("subprocess.run") as run:
                run.return_value.stdout = "{}"
                _submit(pdk, Path("request.json"), Path("."), "mc", explicit)
                args = run.call_args.args[0]
                self.assertEqual("--wait-for-capacity" in args, wait)
                if explicit:
                    self.assertEqual(args[args.index("--backend") + 1], explicit)

    def test_samples_are_returned_in_index_order(self):
        out = parse_mc_envelope({"corners": [row(1, value=2.0), row(0)]}, ["v"], 2, ["tt_mm"])
        self.assertEqual(out, {"tt_mm": [{"v": 1.0}, {"v": 2.0}]})

    def test_missing_failed_or_unmeasured_samples_are_refused(self):
        for corners in ([row(0)], [row(0), row(1, status="error")],
                        [row(0), row(1, value=None)], []):
            with self.assertRaises(RuntimeError):
                parse_mc_envelope({"corners": corners}, ["v"], 2, ["tt_mm"])

    def test_the_response_must_match_the_requested_population(self):
        complete = [row(0), row(1)]
        for corners, processes in (
                ([row(0), row(1), row(0)], ["tt_mm"]),         # repeated index
                ([row(0), row(2)], ["tt_mm"]),                 # out of range
                (complete, ["tt_mm", "ff_mm"]),                # a process is absent
                (complete, ["ss_mm"]),                         # unrequested process
                ([row(0), row(1, value=float("nan"))], ["tt_mm"]),
                ([row(0), row(1, value="inf")], ["tt_mm"])):
            with self.assertRaises(RuntimeError):
                parse_mc_envelope({"corners": corners}, ["v"], 2, processes)


if __name__ == "__main__":
    unittest.main()
