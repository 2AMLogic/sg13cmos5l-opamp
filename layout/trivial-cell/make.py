#!/usr/bin/env python3
"""Write trivial.gds: one 1 um x 1 um Metal1 square (layer 8/0), byte-reproducible.

    uv run --no-project --with klayout==0.30.14 python layout/trivial-cell/make.py
"""
from pathlib import Path

import klayout.db as kdb

layout = kdb.Layout()
layout.dbu = 0.001
layout.create_cell("trivial").shapes(layout.layer(8, 0)).insert(kdb.Box(0, 0, 1000, 1000))
options = kdb.SaveLayoutOptions()
options.gds2_write_timestamps = False
layout.write(str(Path(__file__).with_name("trivial.gds")), options)
