import unittest

import numpy as np

from experiment import PAIRS, TRAIN, generate, route, choose, prior_costs, evaluate


class GraphTests(unittest.TestCase):
    def test_fixed_predictions(self):
        for x, y in zip(generate(8, "switch"), generate(8, "switch")):
            np.testing.assert_array_equal(x, y)
            self.assertFalse(x.flags.writeable)

    def test_held_out_truth_unavailable_at_decision(self):
        c, p, y = generate(2, "switch")
        first = route(c, p, y)
        for t in (0, 37, 300):
            changed = y.copy()
            changed[TRAIN + t:] = 1 - changed[TRAIN + t:]
            for name, indices in route(c, p, changed).items():
                np.testing.assert_array_equal(indices[:t + 1], first[name][:t + 1])

    def test_only_same_context_updates(self):
        costs = np.array([[1.0, np.nan], [0.0, 1.0], [1.0, 1.0]])
        prior = prior_costs(costs, np.array([0, 1, 0]), 0.5)
        np.testing.assert_allclose(prior, [[.25, .25], [.25, .25], [.625, .25]])

    def test_offline_node_never_selected(self):
        for indices in route(*generate(0, "offline")).values():
            self.assertFalse((PAIRS[indices] == 0).any())

    def test_insufficient_nodes(self):
        with self.assertRaises(ValueError):
            choose(np.zeros(6), np.array([[True, False, False, False]]))

    def test_no_change_to_training_set_at_switch(self):
        for x, y in zip(generate(5, "stable"), generate(5, "switch")):
            np.testing.assert_array_equal(x[:TRAIN], y[:TRAIN])

    def test_scores_are_bounded(self):
        for cost in evaluate(11, "offline").values():
            self.assertTrue(0 <= cost <= 1)
