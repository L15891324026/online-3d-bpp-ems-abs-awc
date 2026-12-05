"""Unit tests for the corrected core components.

Run with:
    python -m unittest discover -s tests -p "test_*.py"
"""

import math
import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.algorithms.ems.Empty_Maximal_Spaces import _fits_inside_ems
from src.bpp.algorithms.ems.Select_Best_Placement import _percentile_ranks
from src.bpp.algorithms.ems.Update_EMSL import Update_EMSL
from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import AdaptiveWeightController, Bin, EMS, Item
from src.bpp.core.Generate_Packing_Dataset import random_recursive_cut
from src.bpp.core.Metrics import compute_metrics


class TestPercentileRanks(unittest.TestCase):
    def test_distinct(self):
        self.assertEqual(_percentile_ranks([1, 2, 3]), [0.0, 0.5, 1.0])

    def test_ties(self):
        self.assertEqual(_percentile_ranks([1, 1, 2]), [0.25, 0.25, 1.0])

    def test_single(self):
        self.assertEqual(_percentile_ranks([7]), [0.5])

    def test_all_ties(self):
        self.assertEqual(_percentile_ranks([2, 2, 2]), [0.5, 0.5, 0.5])


class TestAdaptiveWeightController(unittest.TestCase):
    def test_zero_delta_does_not_crash(self):
        controller = AdaptiveWeightController(warmup=1)
        for _ in range(5):
            controller.update((0.0, 0.0, 0.0))
        self.assertAlmostEqual(sum(controller.get_weights()), 1.0)

    def test_weights_sum_to_one(self):
        controller = AdaptiveWeightController(warmup=1)
        for norms in [(0.1, 0.9, 0.5), (0.9, 0.1, 0.2), (0.4, 0.4, 0.9)]:
            controller.update(norms)
            self.assertAlmostEqual(sum(controller.get_weights()), 1.0)

    def test_projection_bounds(self):
        controller = AdaptiveWeightController(
            a0=0.98, b0=0.01, c0=0.01, warmup=1, w_min=0.05, w_max=0.9
        )
        controller._project()
        weights = controller.get_weights()
        self.assertAlmostEqual(sum(weights), 1.0)
        for weight in weights:
            self.assertGreaterEqual(weight, 0.05 - 1e-9)
            self.assertLessEqual(weight, 0.9 + 1e-9)

    def test_momentum_keeps_simplex(self):
        controller = AdaptiveWeightController(warmup=1, momentum=0.5)
        for norms in [(0.2, 0.7, 0.9), (0.8, 0.3, 0.1), (0.5, 0.5, 0.5)]:
            controller.update(norms)
            weights = controller.get_weights()
            self.assertAlmostEqual(sum(weights), 1.0)
            self.assertTrue(all(weight >= 0 for weight in weights))

    def test_disabled_keeps_initial(self):
        controller = AdaptiveWeightController(
            enabled=False, a0=0.5, b0=0.25, c0=0.25
        )
        for _ in range(10):
            controller.update((0.9, 0.9, 0.9))
        self.assertEqual(controller.get_weights(), (0.5, 0.25, 0.25))


class TestUpdateEMSL(unittest.TestCase):
    def test_geometric_duplicates_are_deduplicated(self):
        # 一个 10x10x10 的容器，放入一个占满左半边的物品，其右侧空间
        # 只应保留一个几何相同的 EMS。
        items = [Item(10, 10, 10)]
        items[0].x_min, items[0].y_min, items[0].z_min = 0, 0, 0
        items[0].x_max, items[0].y_max, items[0].z_max = 5, 10, 10
        ems_list = [EMS(0, 0, 0, 5, 10, 10), EMS(0, 0, 0, 5, 10, 10)]
        result = Update_EMSL(ems_list, items[0])
        keys = {(e.x, e.y, e.z, e.x_max, e.y_max, e.z_max) for e in result}
        self.assertEqual(len(keys), len(result))

    def test_pruning_bounds(self):
        item = Item(10, 10, 10)
        item.x_min, item.y_min, item.z_min = 0, 0, 0
        item.x_max, item.y_max, item.z_max = 2, 2, 2
        ems_list = [EMS(0, 0, 0, 10, 10, 10)]
        result = Update_EMSL(
            ems_list, item, min_item_volume=1000, min_item_dimension=10
        )
        for ems in result:
            self.assertGreaterEqual(ems.volume, 1000)
            self.assertGreaterEqual(ems.min_dimension, 10)


class TestEmsContainment(unittest.TestCase):
    def test_fits(self):
        ems = EMS(0, 0, 0, 10, 8, 6)
        self.assertTrue(_fits_inside_ems(ems, (10, 8, 6)))
        self.assertFalse(_fits_inside_ems(ems, (11, 8, 6)))
        self.assertFalse(_fits_inside_ems(ems, (10, 9, 6)))
        self.assertFalse(_fits_inside_ems(ems, (10, 8, 7)))


class TestMetrics(unittest.TestCase):
    def _make_bin(self, reason, items):
        bin_ = Bin(10, 10, 10)
        bin_.close_reason = reason
        bin_.placed_items = items
        return bin_

    def test_effective_and_active(self):
        item_a = Item(5, 10, 10)
        item_a.x_min, item_a.y_min, item_a.z_min = 0, 0, 0
        item_a.x_max, item_a.y_max, item_a.z_max = 5, 10, 10
        item_b = Item(10, 10, 10)
        item_b.x_min, item_b.y_min, item_b.z_min = 0, 0, 0
        item_b.x_max, item_b.y_max, item_b.z_max = 10, 10, 10
        bins = [
            self._make_bin("rule2", [item_a]),
            self._make_bin("active", [item_b]),
        ]
        metrics = compute_metrics(bins, 1000)
        self.assertEqual(metrics.ubc, 2)
        self.assertAlmostEqual(metrics.ebu, 0.5)
        self.assertAlmostEqual(metrics.tbu, 1.0)
        self.assertEqual(metrics.n_effective, 1)
        self.assertEqual(metrics.n_active_at_end, 1)
        self.assertAlmostEqual(metrics.avg_util_all, 0.75)
        self.assertAlmostEqual(metrics.gap_to_lb, 0.0)

    def test_single_active_bin_has_no_ebu(self):
        item = Item(5, 10, 10)
        item.x_min, item.y_min, item.z_min = 0, 0, 0
        item.x_max, item.y_max, item.z_max = 5, 10, 10
        metrics = compute_metrics([self._make_bin("active", [item])], 1000)
        self.assertEqual(metrics.n_effective, 0)
        self.assertEqual(metrics.ebu, 0.0)
        self.assertAlmostEqual(metrics.tbu, 0.5)


class TestDatasetGenerator(unittest.TestCase):
    def test_n64_keeps_full_volume(self):
        blocks = random_recursive_cut(100, 100, 100, 64, 10, 0.35, seed=42)
        self.assertEqual(len(blocks), 64)
        self.assertEqual(sum(l * w * h for l, w, h in blocks), 1_000_000)

    def test_small_n_does_not_truncate_volume(self):
        blocks = random_recursive_cut(100, 100, 100, 8, 10, 0.35, seed=42)
        self.assertGreaterEqual(len(blocks), 8)
        self.assertEqual(sum(l * w * h for l, w, h in blocks), 1_000_000)


class TestConfigValidation(unittest.TestCase):
    def test_bad_close_rule(self):
        with self.assertRaises(ValueError):
            EMSConfig(close_rule="bogus").validate()

    def test_bad_init_weights(self):
        with self.assertRaises(ValueError):
            EMSConfig(awc_init=(0.5, 0.5, 0.5)).validate()

    def test_bad_bounds(self):
        with self.assertRaises(ValueError):
            EMSConfig(awc_w_min=0.8, awc_w_max=0.2).validate()


if __name__ == "__main__":
    unittest.main()