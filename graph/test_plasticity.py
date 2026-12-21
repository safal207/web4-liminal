import unittest

import numpy as np

import experiment
from plasticity import GROUPS, evaluate, rates, scores


class PlasticityTests(unittest.TestCase):
    def test_isolated_shift(self):
        gap = np.zeros((170, 2))
        gap[64:, 0] = 1
        alpha = rates(gap)
        self.assertTrue((alpha[:80] == .01).all())
        np.testing.assert_array_equal(alpha[80], [.15, .01])
        self.assertEqual(alpha[-1, 0], .01)

    def test_missing_history(self):
        gap = np.r_[np.zeros(64), np.full(15, np.nan), np.ones(17)]
        self.assertEqual(rates(gap[:, None])[-1, 0], .15)

    def test_no_lookahead(self):
        c, p, y = experiment.generate(7, "switch")
        before = scores(c, p, y)
        changed = p.copy()
        changed[320:, :2] = 1 - changed[320:, :2]
        labels = y.copy()
        labels[320:] = 1 - labels[320:]
        np.testing.assert_array_equal(before[:321], scores(c, changed, labels)[:321])

    def test_feedback_is_local(self):
        c, p, y = experiment.generate(8, "stable")
        changed = p.copy()
        changed[c == 0, 0] = 1 - changed[c == 0, 0]
        a, b = scores(c, p, y), scores(c, changed, y)
        np.testing.assert_array_equal(a[c == 1], b[c == 1])
        np.testing.assert_array_equal(a[:, 0, 3:], b[:, 0, 3:])

    def test_disjoint_seeds(self):
        self.assertFalse(set(GROUPS["original"]).intersection(GROUPS["fresh"]))

    def test_prior_baselines_match(self):
        for scenario in experiment.SCENARIOS:
            old = experiment.evaluate(13, scenario)
            actual = evaluate(13, scenario)
            np.testing.assert_array_equal(actual[3:], [old["graph"], old["frozen_graph"],
                                                       old["all_available"]])
