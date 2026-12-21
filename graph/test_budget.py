import unittest

import numpy as np

from budget import Router, simulate, POLICIES, SEEDS
from experiment import generate, TRAIN, TEST, PAIRS


class BudgetTests(unittest.TestCase):
    def test_hidden_answers_and_budget(self):
        c, p, y = generate(99, "offline")
        live = np.isfinite(p)[None]
        for mode in POLICIES:
            seen = np.zeros_like(p, dtype=bool)

            def query(t, nodes):
                self.assertEqual(nodes.shape, (1, 2))
                self.assertLess(nodes[0, 0], nodes[0, 1])
                self.assertTrue(live[0, t, nodes].all())
                seen[t, nodes] = True
                return p[t, nodes]

            original = simulate(mode, c[None], live, query, y[None])
            self.assertTrue((seen.sum(axis=1) == 2).all())
            modified = np.where(seen, p, 1 - p)
            replay = simulate(mode, c[None], live, lambda t, n: modified[t, n], y[None])
            np.testing.assert_array_equal(original[1], replay[1])
            np.testing.assert_array_equal(original[0], replay[0])

    def test_labels_arrive_after_selection(self):
        c, p, y = generate(67, "switch")
        alt = y.copy()
        alt[TRAIN + 60:] ^= 1
        args = ("hybrid", c[None], np.isfinite(p)[None], lambda t, n: p[t, n])
        a = simulate(*args, y[None])[1]
        b = simulate(*args, alt[None])[1]
        np.testing.assert_array_equal(a[:, :61], b[:, :61])

    def test_only_selected_edge_changes(self):
        router = Router("hybrid", 1)
        router.observe(np.array([1]), np.ones((1, 4), bool), np.array([3]),
                       np.array([[1., 1.]]), np.array([0]))
        self.assertEqual(router.count.sum(), 1)
        self.assertEqual(router.cost[0, 1, 3], 1)
        self.assertEqual(np.count_nonzero(router.cost != .25), 1)

    def test_frozen_state(self):
        router = Router("frozen", 1)
        router.frozen = True
        router.observe(np.array([0]), np.ones((1, 4), bool), np.array([0]),
                       np.array([[1., 1.]]), np.array([0]))
        self.assertEqual(router.count.sum(), 0)

    def test_unavailable_and_invalid_feedback(self):
        with self.assertRaises(ValueError):
            Router("hybrid", 1).select(np.array([0]), np.array([[1, 0, 0, 0]], bool))
        with self.assertRaises(ValueError):
            simulate("hybrid", np.array([[0]]), np.ones((1, 1, 4), bool),
                     lambda t, n: np.array([[1., np.nan]]), np.array([[0]]))

    def test_independent_pair_floor(self):
        a, b = np.array([.20, .20, .23, .23])[PAIRS].T
        expected = (a + b + 2 * a * b) / 4
        self.assertAlmostEqual(expected.min(), .12)
        self.assertEqual(len(SEEDS), 100)
        self.assertEqual(TEST, 512)
