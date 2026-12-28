"""Deck composition rules that only bite on some PDK install layouts.

    cd sim && python3 -m unittest discover -s tests
"""

import unittest

from harness.corners import CORNERS, FAMILIES


class LibraryOrder(unittest.TestCase):
    def test_capacitor_library_is_included_first(self):
        # See corners.FAMILIES: any other order loads ihp-sg13g2's cap_cmomi.lib
        # from a symlinked (git checkout) install.
        self.assertEqual(FAMILIES[0], "cap")
        for corner in CORNERS.values():
            self.assertEqual(corner.sections[0], "cap_typ", corner.name)


if __name__ == "__main__":
    unittest.main()
