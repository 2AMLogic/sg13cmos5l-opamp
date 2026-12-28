"""Draw one ~1 pF instance of each metal compensation-capacitor candidate from the PDK's PCells.

Run from the repo root (needs the pinned PDK; see sim/README.md):

    uv run --no-project --with klayout==0.30.14 --with psutil \
        python layout/compcap/make.py

``cap_cmomi`` and ``cap_cmomf`` are registered PCells of the PDK's ``SG13_dev``
library. The MOS candidates are not drawn: at the pinned commit
``moscap_n_code.py`` / ``moscap_p_code.py`` exist, but the cmos5l library does
not register them and its technology has no ``moscap_*`` parameters, so
instantiating them fails with ``KeyError: 'moscap_n_model'``.
Nothing here is drawn by hand: every shape comes from PDK code.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "sim"))
from harness.pdk import find_pdk  # noqa: E402

PDK = find_pdk()
KPY = PDK.path / "libs.tech" / "klayout" / "python"
sys.path[:0] = [str(KPY), str(KPY / "pycell4klayout-api" / "source" / "python")]

import klayout.db as kdb  # noqa: E402

# Sizes give about 1 pF at 27 C (sim/compcap).
CELLS = {
    "cap_cmomi": {"w": "30.5u", "l": "30.5u"},
    "cap_cmomf": {"w": "27.9u", "l": "27.9u"},
}


def main() -> int:
    importlib.import_module("sg13cmos5l_pycell_lib")
    library = kdb.Library.library_by_name("SG13_dev")
    if library is None:  # klayout binds PCell libraries to their technology
        library = next(
            lib for lib in map(kdb.Library.library_by_id, kdb.Library.library_ids())
            if lib.name() == "SG13_dev"
        )

    # The PCell wrapper runs Tcl GUI callbacks whenever tkinter happens to be
    # imported, and they fail headless. Sizes are given explicitly, so skip them.
    sys.modules.pop("tkinter", None)

    for name, params in CELLS.items():
        layout = kdb.Layout()
        layout.dbu = 0.001
        variant = layout.add_pcell_variant(library, library.layout().pcell_id(name), params)
        top = layout.create_cell(name)
        top.insert(kdb.CellInstArray(variant, kdb.Trans()))
        top.flatten(-1, True)
        # Name the two terminals: a label on each Metal4 pin box the PCell drew.
        pin_layer = layout.layer(50, 2)
        boxes = sorted((s.bbox() for s in top.shapes(pin_layer).each()),
                       key=lambda b: (b.left, b.bottom))
        for net, box in zip(("PLUS", "MINUS"), boxes, strict=True):
            top.shapes(pin_layer).insert(kdb.Text(net, kdb.Trans(box.center() - kdb.Point())))
        options = kdb.SaveLayoutOptions()
        options.write_context_info = False
        options.gds2_write_timestamps = False
        out = HERE / f"{name}.gds"
        layout.write(str(out), options)
        box = top.dbbox()
        print(f"{name}: {box.width():.3f} x {box.height():.3f} um = {box.area():.1f} um2")
        for li in layout.layer_indexes():
            info = layout.get_info(li)
            for shape in top.shapes(li).each():
                if shape.is_text():
                    print(f"   text {info.layer}/{info.datatype} {shape.text_string!r} "
                          f"at {shape.text_pos.x / 1000},{shape.text_pos.y / 1000}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
