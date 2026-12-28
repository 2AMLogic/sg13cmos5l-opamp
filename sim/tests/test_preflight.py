"""The smoke workflow must refuse each broken prerequisite before simulating.

    cd sim && python3 -m unittest discover -s tests

Uses fake PDK trees and a fake ngspice; needs neither.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SIM = Path(__file__).resolve().parent.parent
PIN = json.loads((SIM / "pdk.json").read_text())


class PreflightRefusals(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "pdk"
        self.variant = self.root / PIN["default_variant"]
        model = self.variant / PIN["model_lib"]
        model.parent.mkdir(parents=True)
        model.write_text("")
        (self.root / PIN["requires_sibling"] / "libs.tech/ngspice/models").mkdir(parents=True)
        self.stamp(PIN["revision"])
        self.osdi = self.tmp / "osdi"
        self.osdi.mkdir()
        for name in PIN["osdi"]:
            (self.osdi / f"{name}.osdi").write_text("")
        self.fake_ngspice(47)

    def stamp(self, revision):
        (self.root / ".pdk-revision").write_text(revision + "\n")

    def fake_ngspice(self, major):
        exe = self.tmp / "ngspice"
        exe.write_text(
            "#!/bin/sh\n"
            f'[ "$1" = --version ] && {{ echo "** ngspice-{major} : fake"; exit 0; }}\n'
            f'touch "{self.tmp}/simulated"; exit 1\n'
        )
        exe.chmod(0o755)

    def refused(self, diagnostic):
        env = {
            **os.environ,
            "PATH": f"{self.tmp}{os.pathsep}{os.environ['PATH']}",
            "SG13CMOS5L_PDK_PATH": str(self.variant),
            "SG13CMOS5L_OSDI_DIR": str(self.osdi),
            "KLT_SIM_BACKEND": "local",
        }
        proc = subprocess.run(
            [sys.executable, "-m", "harness.cli", "run", "smoke", "--no-write",
             "--workdir", str(self.tmp / "work")],
            cwd=SIM, env=env, capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(diagnostic, proc.stderr)
        self.assertFalse((self.tmp / "simulated").exists(), "ngspice was run on a deck")

    def test_mismatched_revision(self):
        self.stamp("0" * 40)
        self.refused("PDK_REVISION_MISMATCH")

    def test_unverifiable_revision(self):
        (self.root / ".pdk-revision").unlink()
        self.refused("PDK_REVISION_UNKNOWN")

    def test_missing_sibling(self):
        (self.root / PIN["requires_sibling"] / "libs.tech/ngspice/models").rmdir()
        self.refused("SIBLING_MISSING")

    def test_missing_osdi(self):
        (self.osdi / "cap_cmomf.osdi").unlink()
        self.refused("cap_cmomf.osdi")

    def test_old_ngspice(self):
        self.fake_ngspice(45)
        self.refused("ngspice")


if __name__ == "__main__":
    unittest.main()
