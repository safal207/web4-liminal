import unittest

import numpy as np

from hybrid import SEEDS, combine, hybrid_scores
from experiment import TRAIN, generate
from plasticity import GROUPS


class HybridTests(unittest.TestCase):
    def test_isolated_and_unanimous(self):
        alarms = np.array([[.15, .01, .01], [.15, .15, .15], [.15, .15, .01]])
        actual = combine(alarms, np.ones_like(alarms, dtype=bool))
        np.testing.assert_allclose(actual, [[.01]*3, [.15]*3, [.08, .08, .01]])

    def test_absent_peers_do_not_vote(self):
        actual = combine(np.full((2, 3), .15), np.array([[True, False, False],
                                                         [True, False, True]]))
        np.testing.assert_allclose(actual, [[.01, 0, 0], [.15, 0, .15]])

    def test_fresh_seeds(self):
        for old in GROUPS.values():
            self.assertTrue(set(SEEDS).isdisjoint(old))

    def test_future_and_current_labels_hidden(self):
        c, p, y = generate(31, "switch")
        changed = y.copy()
        changed[TRAIN + 20:] ^= 1
        a, b = hybrid_scores(c, p, y), hybrid_scores(c, p, changed)
        np.testing.assert_array_equal(a[:TRAIN + 21], b[:TRAIN + 21])

    def test_offline_memory_stays_constant_per_context(self):
        c, p, y = generate(41, "offline")
        scores = hybrid_scores(c, p, y)[TRAIN:]
        for k in (0, 1):
            values = scores[c[TRAIN:] == k, :3]
            self.assertTrue((values == values[0]).all())
