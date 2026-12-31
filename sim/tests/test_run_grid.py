"""Local grid scheduling with a stub simulator."""

import os
import threading
import unittest
from pathlib import Path
from unittest.mock import patch, sentinel

from harness import runner
from harness.corners import CORNERS, build_grid


class LocalGrid(unittest.TestCase):
    @patch.dict(os.environ, KLT_SIM_BACKEND="local")
    def test_threaded_results_follow_grid_order_when_callbacks_finish_in_reverse(self):
        points = build_grid([CORNERS["tt"]], [27], [1.1, 1.2])
        first = runner.PointResult(points[0], "ok")
        second = runner.PointResult(points[1], "failed")
        second_reported = threading.Event()
        worker = threading.local()
        callbacks = []

        def run_point(tb, pdk, point, workdir, **kwargs):
            worker.point = point
            if point == first.point:
                self.assertTrue(second_reported.wait(timeout=5), "second callback never ran")
                return first
            return second

        def on_result(result):
            self.assertIs(result.point, worker.point)
            callbacks.append(result)
            if result is second:
                second_reported.set()

        with patch.object(runner, "run_point", run_point):
            results = runner.run_grid(sentinel.tb, sentinel.pdk, points, Path("."),
                                      jobs=2, on_result=on_result)

        self.assertEqual(callbacks, [second, first])
        self.assertEqual(results, [first, second])
