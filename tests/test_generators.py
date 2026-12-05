"""Tests for the multi-generator dataset layer."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.core.Generators import generate

BASE = {
    "n": 64,
    "M": 2,
    "min_size": 10,
    "seed_cut": 42,
}

GENERATORS = [
    "recursive_cut",
    "uniform",
    "lognormal",
    "bimodal",
    "aspect_ratio",
]


def _dataset(generator):
    dataset = dict(BASE)
    dataset.update({"generator": generator, "id": generator})
    if generator == "recursive_cut":
        dataset["max_dim_prob"] = 0.35
    return dataset


class TestGenerators(unittest.TestCase):
    def test_all_generators_valid(self):
        for generator in GENERATORS:
            with self.subTest(generator=generator):
                items, metadata = generate(_dataset(generator), 1)
                self.assertEqual(len(items), 128)
                self.assertEqual(metadata.item_count, 128)
                for item in items:
                    size = item.get_size()
                    self.assertGreaterEqual(min(size), 10)
                    self.assertLessEqual(max(size), 100)
                    self.assertGreaterEqual(size[0] * size[1] * size[2], 1000)

    def test_deterministic(self):
        for generator in GENERATORS:
            with self.subTest(generator=generator):
                first, _ = generate(_dataset(generator), 7)
                second, _ = generate(_dataset(generator), 7)
                self.assertEqual(
                    [item.get_size() for item in first],
                    [item.get_size() for item in second],
                )

    def test_fill_ratio_aligned(self):
        for generator in GENERATORS[1:]:
            with self.subTest(generator=generator):
                _, metadata = generate(_dataset(generator), 1)
                self.assertGreater(metadata.fill_ratio, 1.5)
                self.assertLess(metadata.fill_ratio, 2.5)

    def test_shuffle_changes_order_not_content(self):
        _, metadata_a = generate(_dataset("uniform"), 1)
        items_a, _ = generate(_dataset("uniform"), 1)
        items_b, _ = generate(_dataset("uniform"), 2)
        self.assertEqual(
            sorted(item.get_size() for item in items_a),
            sorted(item.get_size() for item in items_b),
        )
        self.assertNotEqual(
            [item.get_size() for item in items_a],
            [item.get_size() for item in items_b],
        )


if __name__ == "__main__":
    unittest.main()