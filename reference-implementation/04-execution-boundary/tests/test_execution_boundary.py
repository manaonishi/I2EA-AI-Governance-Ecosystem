"""Tests for the Project Sakura execution boundary."""

import sys
import unittest
from pathlib import Path

import yaml


BASE = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE / "src"))

from execution_boundary import evaluate_execution_boundary
from direct_intervention import check_direct_intervention


class ExecutionBoundaryTests(unittest.TestCase):

    def setUp(self):

        self.configuration = yaml.safe_load(
            (
                BASE
                / "config"
                / "01-execution-configuration.yaml"
            ).read_text(encoding="utf-8")
        )

        self.transaction_id = "TX-TEST-001"

        self.evaluation_result = {
            "transaction_id": self.transaction_id,

            "decision": {
                "transaction_id": self.transaction_id,
                "decision_id": "TX-TEST-001-DEC-001",
                "decision": "ALLOW",
                "execution_decision_performed": True,
            },

            "authority": {
                "transaction_id": self.transaction_id,
                "decision_id": "TX-TEST-001-DEC-001",
                "existing_authority_verified": True,
            },
        }

        self.execution_context = {
            "device_id": "DEV-001",
            "ai_system_id": "AI-001",
            "model_id": "MDL-001",
            "model_version": "1.0",
        }

        self.intervention_context = {
            "retrieval_status": "RETRIEVED",
            "instructions": [],
        }

    def evaluate(self, expected):

        result = evaluate_execution_boundary(
            self.configuration,
            self.evaluation_result,
            self.execution_context,
            self.intervention_context,
        )

        self.assertEqual(
            result["execution_disposition"],
            expected,
            result["rationale"],
        )

        self.assertEqual(
            result["transaction_id"],
            self.transaction_id,
        )

        self.assertEqual(
            result["execution_mode"],
            "SIMULATED",
        )

        self.assertEqual(
            result["execution_status"],
            "NOT_STARTED",
        )

        self.assertIs(
            result["execution_authorized"],
            False,
        )

        self.assertIs(
            result["operational_use_authorized"],
            False,
        )

        return result

    def add_stop_instruction(self):

        self.intervention_context["instructions"].append({
            "intervention_id": "INT-TEST-001",
            "transaction_id": self.transaction_id,
            "issuer_id": "ISSUER-TEST-001",
            "issuer_authorized": True,
            "action": "STOP",
            "active": True,
        })

    def test_all_conditions_satisfied(self):

        result = self.evaluate("ALLOW")

        self.assertTrue(
            all(
                item["status"] == "PASS"
                for item in result["boundary_checks"][
                    "technical_conditions"
                ]["condition_results"]
            )
        )

    def test_upstream_hold(self):

        self.evaluation_result["decision"]["decision"] = "HOLD"

        self.evaluate("HOLD")

    def test_upstream_deny(self):

        self.evaluation_result["decision"]["decision"] = "DENY"

        self.evaluate("DENY")

    def test_unverified_authority(self):

        self.evaluation_result["authority"][
            "existing_authority_verified"
        ] = False

        self.evaluate("HOLD")

    def test_transaction_mismatch(self):

        self.evaluation_result["authority"][
            "transaction_id"
        ] = "TX-OTHER"

        self.evaluate("DENY")

    def test_unauthorized_device(self):

        self.execution_context["device_id"] = "DEV-002"

        self.evaluate("DENY")

    def test_unauthorized_model(self):

        self.execution_context["model_id"] = "MDL-002"

        self.evaluate("DENY")

    def test_missing_technical_information(self):

        del self.execution_context["device_id"]

        self.evaluate("HOLD")

    def test_required_additional_conditions(self):

        for condition in (
            "mandatory_waiting_period",
            "external_verification",
            "final_human_approval",
        ):

            with self.subTest(condition=condition):

                self.configuration[condition]["required"] = True

                try:
                    self.evaluate("HOLD")

                finally:
                    self.configuration[condition]["required"] = False

    def test_direct_stop_before_execution(self):

        self.add_stop_instruction()

        result = self.evaluate("DENY")

        self.assertEqual(
            result["boundary_checks"][
                "direct_intervention"
            ]["intervention_status"],
            "ACTIVE_STOP",
        )

    def test_intervention_retrieval_failure(self):

        self.intervention_context[
            "retrieval_status"
        ] = "UNAVAILABLE"

        self.evaluate("HOLD")

    def test_direct_stop_during_execution(self):

        self.add_stop_instruction()

        result = check_direct_intervention(
            self.configuration,
            self.transaction_id,
            self.intervention_context,
            execution_status="IN_PROGRESS",
        )

        self.assertEqual(
            result["disposition"],
            "STOP",
        )

        self.assertEqual(
            result["intervention_status"],
            "ACTIVE_STOP",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
