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
            "transaction_id": self.transaction_id,
            "employee_id": "EMP-TEST-001",
            "ai_system_id": "AI-001",
            "model_id": "MDL-001",
            "model_version": "1.0",
            "device_id": "DEV-001",
            "activity": "SEND_EXTERNAL",
            "project_id": "PRJ-001",
            "folder_id": "FLD-002",
            "document_id": "DOC-002",
            "document_version": "1.0",
            "artifact_sha256": "a" * 64,
            "business_partner_id": "BP-001",
            "contact_id": "CT-001",
            "recipient_email": "alex@aoba.example",
        }

        self.evaluation_result["evaluated_context"] = (
            self.execution_context.copy()
        )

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

        self.evaluation_result["evaluated_context"][
            "device_id"
        ] = "DEV-002"

        result = self.evaluate("DENY")

        self.assertEqual(
            result["boundary_checks"][
                "technical_conditions"
            ]["disposition"],
            "DENY",
        )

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

    def test_invalid_configuration(self):

        self.configuration = None

        self.evaluate("DENY")

    def test_ai_based_control_prohibited(self):

        self.configuration["execution_control"][
            "ai_based_evaluation_permitted"
        ] = True

        self.evaluate("DENY")

    def test_policy_interpretation_prohibited(self):

        self.configuration["execution_control"][
            "policy_interpretation_permitted"
        ] = True

        self.evaluate("DENY")

    def test_upstream_decision_modification_prohibited(self):

        self.configuration["execution_control"][
            "upstream_decision_modification_permitted"
        ] = True

        self.evaluate("DENY")

    def test_missing_mandatory_technical_condition(self):

        self.configuration["technical_boundary"][
            "conditions"
        ] = [
            condition
            for condition in self.configuration[
                "technical_boundary"
            ]["conditions"]
            if condition["condition_type"]
            != "AUTHORIZED_DEVICE"
        ]

        self.evaluate("DENY")

    def test_disabled_mandatory_technical_condition(self):

        for condition in self.configuration[
            "technical_boundary"
        ]["conditions"]:

            if condition["condition_type"] == "AUTHORIZED_AI_MODEL":
                condition["required"] = False

        self.evaluate("DENY")

    def test_duplicate_condition_id(self):

        conditions = self.configuration[
            "technical_boundary"
        ]["conditions"]

        conditions[1]["condition_id"] = (
            conditions[0]["condition_id"]
        )

        self.evaluate("DENY")

    def test_disabled_direct_intervention(self):

        self.configuration["direct_intervention"][
            "enabled"
        ] = False

        self.evaluate("DENY")

    def test_disabled_evidence_recording(self):

        self.configuration["evidence_recording"][
            "required"
        ] = False

        self.evaluate("DENY")

    def test_operational_use_prohibited(self):

        self.configuration["implementation_scope"][
            "operational_use_authorized"
        ] = True

        self.evaluate("DENY")

    def test_invalid_additional_condition_configuration(self):

        self.configuration["final_human_approval"][
            "required"
        ] = "false"

        self.evaluate("DENY")

    def test_execution_context_matches(self):

        result = self.evaluate("ALLOW")

        verification = result["boundary_checks"][
            "execution_context_verification"
        ]

        self.assertEqual(
            verification["verification_status"],
            "VERIFIED",
        )

        self.assertEqual(
            len(verification["field_results"]),
            15,
        )

        self.assertTrue(
            all(
                item["status"] == "PASS"
                for item in verification["field_results"]
            )
        )

    def test_execution_context_mismatch(self):

        replacements = {
            "transaction_id": "TX-OTHER",
            "employee_id": "EMP-OTHER",
            "ai_system_id": "AI-002",
            "model_id": "MDL-002",
            "model_version": "2.0",
            "device_id": "DEV-002",
            "activity": "EDIT_DOCUMENT",
            "project_id": "PRJ-OTHER",
            "folder_id": "FLD-001",
            "document_id": "DOC-001",
            "document_version": "2.0",
            "artifact_sha256": "b" * 64,
            "business_partner_id": "BP-OTHER",
            "contact_id": "CT-OTHER",
            "recipient_email": "other@example.com",
        }

        for field, replacement in replacements.items():

            with self.subTest(field=field):

                original = self.execution_context[field]

                self.execution_context[field] = replacement

                try:

                    result = self.evaluate("DENY")

                    verification = result["boundary_checks"][
                        "execution_context_verification"
                    ]

                    self.assertEqual(
                        verification["verification_status"],
                        "FAILED",
                    )

                    self.assertNotIn(
                        "technical_conditions",
                        result["boundary_checks"],
                    )

                    failed_fields = [
                        item["field"]
                        for item in verification["field_results"]
                        if item["status"] == "FAIL"
                    ]

                    self.assertEqual(
                        failed_fields,
                        [field],
                    )

                finally:
                    self.execution_context[field] = original

    def test_missing_evaluated_context(self):

        del self.evaluation_result["evaluated_context"]

        self.evaluate("HOLD")

    def test_missing_execution_context_fields(self):

        for field in tuple(self.execution_context):

            with self.subTest(field=field):

                original = self.execution_context.pop(field)

                try:
                    self.evaluate("HOLD")

                finally:
                    self.execution_context[field] = original

    def test_invalid_artifact_hash(self):

        self.execution_context["artifact_sha256"] = (
            "invalid-hash"
        )

        self.evaluate("HOLD")

    def test_evaluated_context_transaction_mismatch(self):

        self.evaluation_result["evaluated_context"][
            "transaction_id"
        ] = "TX-OTHER"

        self.evaluate("DENY")

    def test_missing_evaluated_context_fields(self):

        evaluated = self.evaluation_result["evaluated_context"]

        for field in tuple(evaluated):

            with self.subTest(field=field):

                original = evaluated.pop(field)

                try:

                    expected = (
                        "DENY"
                        if field == "transaction_id"
                        else "HOLD"
                    )

                    self.evaluate(expected)

                finally:
                    evaluated[field] = original

if __name__ == "__main__":
    unittest.main(verbosity=2)
