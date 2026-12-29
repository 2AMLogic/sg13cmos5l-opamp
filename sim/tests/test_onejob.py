"""One request cannot sweep the supply, so asking it to is refused.

    cd sim && python3 -m unittest discover -s tests
"""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import onejob


def points(*vdds):
    return [SimpleNamespace(vdd=v, temp_c=27.0) for v in vdds]


class SingleDeck(unittest.TestCase):
    def refused(self, deck: str, pts) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deck.spice"
            path.write_text(deck)
            with mock.patch.object(onejob.fleet, "_submit") as submit:
                with self.assertRaises(SystemExit) as caught:
                    onejob.run(SimpleNamespace(include_path=path), None, pts, Path(tmp) / "w")
                submit.assert_not_called()
        return str(caught.exception)

    def test_a_supply_axis_is_refused(self):
        self.assertIn("one supply", self.refused("v1 a 0 1\n", points(1.08, 1.2)))

    def test_a_deck_using_a_frozen_parameter_is_refused(self):
        for deck in ("v1 a 0 {vdd_val}\n", "r1 a 0 {1k + TEMP_C}\n"):
            self.assertIn("cannot sweep", self.refused(deck, points(1.2)))


if __name__ == "__main__":
    unittest.main()
