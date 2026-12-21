import unittest
from dataclasses import replace
from unittest.mock import patch

from check import Proposal, evaluate, lineage

P = Proposal("cause-1", "demo-service")


class GateTests(unittest.TestCase):
    def test_lineage(self):
        self.assertTrue(lineage(P, True))
        self.assertFalse(lineage(P, False))

    def test_missing_or_unrelated_approval_stops_before_policy(self):
        with patch("check.run") as runner:
            for a in (None, True, replace(P, resource="other"), replace(P, cause="other"),
                      replace(P, actor="someone"), replace(P, environment="production")):
                self.assertEqual(evaluate(P, a, environment_verified=True), "BLOCK_CML")
            runner.assert_not_called()

    def test_input_scope(self):
        for p in (replace(P, environment="production"), replace(P, cause=" "),
                  replace(P, intent="other")):
            self.assertEqual(evaluate(p, p, environment_verified=True), "BLOCK_INPUT")
        self.assertEqual(evaluate(P, P, environment_verified="true"), "BLOCK_INPUT")

    def test_unavailable_or_ambiguous(self):
        with patch("check.run", side_effect=FileNotFoundError):
            self.assertEqual(evaluate(P, P, environment_verified=True), "BLOCK_UNAVAILABLE")
        for reply in ("ESCALATE", "", "ALLOW\nBLOCK", "SIMULATED"):
            with patch("check.run", return_value=reply) as runner:
                self.assertEqual(evaluate(P, P, environment_verified=True), "BLOCK_INVALID_RESPONSE")
                self.assertEqual(runner.call_count, 1)


class IntegrationTests(unittest.TestCase):
    def test_unverified_environment(self):
        self.assertEqual(evaluate(P, P, environment_verified=False), "BLOCK_PYTHIA")

    def test_matching_scope(self):
        self.assertEqual(evaluate(P, replace(P), environment_verified=True), "SIMULATED")

    def test_contradictory_cause(self):
        self.assertEqual(evaluate(P, P, environment_verified=True, envelope_id="other"), "REJECT")

    def test_pending_parent(self):
        self.assertEqual(evaluate(P, P, environment_verified=True, parent="missing"), "HOLD")
