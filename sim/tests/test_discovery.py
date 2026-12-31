"""One discovery uses one merged configuration read.

    cd sim && python3 -m unittest discover -s tests

Uses fake PDK trees; needs neither a PDK nor a simulator.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import pdk  # noqa: E402


class SingleConfigRead(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sim = Path(tmp.name)
        for label in ("old", "new"):
            model = self.sim / label / "variant" / "model.lib"
            model.parent.mkdir(parents=True)
            model.write_text("")
            (self.sim / label / "sibling/libs.tech/ngspice/models").mkdir(parents=True)
            (self.sim / label / ".pdk-revision").write_text("rev\n")
        (self.sim / pdk.CONFIG_FILENAME).write_text(json.dumps({
            "name": "fake",
            "model_lib": "model.lib",
            "default_variant": "variant",
            "requires_sibling": "sibling",
            "revision": "rev",
        }))
        self.select("old")
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for key in ("PDK", "PDK_ROOT", "FAKE_PDK_PATH", "FAKE_OSDI_DIR"):
            os.environ.pop(key, None)

    def select(self, label):
        (self.sim / pdk.LOCAL_CONFIG_FILENAME).write_text(json.dumps({
            "search_roots": [label],
            "osdi": [f"{label}_model"],
        }))

    def assert_selected(self, found, label):
        self.assertEqual(found.path, self.sim / label / "variant")
        self.assertEqual(found.osdi_names, (f"{label}_model",))

    def test_override_changing_after_the_read_is_not_mixed_in(self):
        load = pdk._load_config

        def load_then_change(sim_dir):
            config = load(sim_dir)
            self.select("new")
            return config

        with mock.patch.object(pdk, "_load_config", side_effect=load_then_change) as spy:
            found = pdk.find_pdk(self.sim)

        self.assertEqual(spy.call_count, 1)
        self.assert_selected(found, "old")

    def test_stable_config(self):
        self.assert_selected(pdk.find_pdk(self.sim), "old")

    def test_environment_path_overrides_config(self):
        os.environ["PDK"] = "other-variant"
        os.environ["FAKE_PDK_PATH"] = str(self.sim / "new" / "variant")
        found = pdk.find_pdk(self.sim)
        self.assertEqual(found.path, self.sim / "new" / "variant")
        self.assertEqual(found.variant, "variant")
        self.assertEqual(found.source, "FAKE_PDK_PATH")


if __name__ == "__main__":
    unittest.main()
