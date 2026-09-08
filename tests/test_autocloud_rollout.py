"""
Test suite for AutoCloud Autonomous Rollout Review Evaluator.
"""

import json
import pytest
from scripts.evaluate_autocloud_rollout import AutoCloudRolloutEvaluator


class TestAutoCloudRolloutReview:
    def test_evaluator_advance_when_healthy(self):
        evaluator = AutoCloudRolloutEvaluator()
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 110.0,
            "groundedness_score": 0.95,
            "hallucination_rate": 0.01,
            "security_violations": 0,
        })
        assert decision == "ADVANCE"
        assert len(scorecard["critical_failures"]) == 0
        assert len(scorecard["warnings"]) == 0

    def test_evaluator_hold_on_elevated_latency(self):
        evaluator = AutoCloudRolloutEvaluator(max_p99_latency_ms=200.0)
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 250.0,  # within 1.5x warning threshold
            "groundedness_score": 0.90,
            "hallucination_rate": 0.02,
            "security_violations": 0,
        })
        assert decision == "HOLD"
        assert len(scorecard["warnings"]) == 1
        assert "within warning threshold" in scorecard["warnings"][0]

    def test_evaluator_rollback_on_error_spike(self):
        evaluator = AutoCloudRolloutEvaluator(error_rate_ceiling=0.001)
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.02,  # 2% error rate
            "p99_latency_ms": 150.0,
            "groundedness_score": 0.90,
            "hallucination_rate": 0.02,
            "security_violations": 0,
        })
        assert decision == "ROLLBACK"
        assert any("Error rate" in f for f in scorecard["critical_failures"])

    def test_evaluator_rollback_on_low_groundedness(self):
        evaluator = AutoCloudRolloutEvaluator(min_groundedness=0.80)
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 100.0,
            "groundedness_score": 0.65,  # Hallucinated answer
            "hallucination_rate": 0.15,
            "security_violations": 0,
        })
        assert decision == "ROLLBACK"
        assert any("Groundedness" in f for f in scorecard["critical_failures"])

    def test_evaluator_rollback_on_security_violation(self):
        evaluator = AutoCloudRolloutEvaluator()
        decision, scorecard = evaluator.evaluate_rollout({
            "error_rate": 0.0001,
            "p99_latency_ms": 100.0,
            "groundedness_score": 0.90,
            "hallucination_rate": 0.01,
            "security_violations": 3,
        })
        assert decision == "ROLLBACK"
        assert any("Security violations" in f for f in scorecard["critical_failures"])
