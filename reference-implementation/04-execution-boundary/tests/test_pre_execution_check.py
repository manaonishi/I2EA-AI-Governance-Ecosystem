"""Tests for final checks immediately before simulated execution."""

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml


BASE = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE / "src"))

from execution_boundary import evaluate_execution_boundary
from load_technical_authorization import load_technical_authorization
from pre_execution_check import perform_pre_execution_check


class PreExecutionCheckTests(unittest.TestCase):

    def setUp(self):

        self.configuration = yaml.safe_load(
            (
                BASE
                / "config"
                / "01-execution-configuration.yaml"
            ).read_text(encoding="utf-8")
        )

        self.transaction_id = "TX-TEST-001"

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

            "evaluated_context":
                self.execution_context.copy(),
        }

        self.intervention_context = {
            "retrieval_status": "RETRIEVED",
            "instructions": [],
        }

        self.boundary_result = evaluate_execution_boundary(
            self.configuration,
            self.evaluation_result,
            self.execution_context,
            self.intervention_context,
        )

        self.assertEqual(
            self.boundary_result["execution_disposition"],
            "ALLOW",
        )

        self.execution_provider = Mock(
            side_effect=lambda: self.execution_context.copy()
        )

        self.intervention_provider = Mock(
            side_effect=lambda: self.intervention_context
        )

    def check(self, expected):

        result = perform_pre_execution_check(
            self.configuration,
            self.evaluation_result,
            self.boundary_result,
            self.execution_provider,
            self.intervention_provider,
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
            result["check_type"],
            "PRE_EXECUTION_CHECK",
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

        self.assertEqual(
            result["initial_boundary_result"],
            self.boundary_result,
        )

        return result

    def test_conditions_unchanged(self):

        result = self.check("ALLOW")

        self.execution_provider.assert_called_once()
        self.intervention_provider.assert_called_once()

        self.assertEqual(
            result["final_boundary_result"][
                "execution_disposition"
            ],
            "ALLOW",
        )

    def test_new_stop_instruction(self):

        self.intervention_context["instructions"].append({
            "intervention_id": "INT-TEST-001",
            "transaction_id": self.transaction_id,
            "issuer_id": "ISSUER-TEST-001",
            "issuer_authorized": True,
            "action": "STOP",
            "active": True,
        })

        result = self.check("DENY")

        self.assertEqual(
            result["final_boundary_result"][
                "boundary_checks"
            ]["direct_intervention"][
                "intervention_status"
            ],
            "ACTIVE_STOP",
        )

    def test_document_changed(self):

        self.execution_context["artifact_sha256"] = (
            "b" * 64
        )

        self.check("DENY")

    def test_recipient_changed(self):

        self.execution_context["recipient_email"] = (
            "other@example.com"
        )

        self.check("DENY")

    def test_device_authorization_revoked(self):

        authorization = load_technical_authorization()

        authorization["authorized_device_ids"] = [
            device_id
            for device_id in authorization[
                "authorized_device_ids"
            ]
            if device_id != self.execution_context["device_id"]
        ]

        with patch(
            "execution_boundary.load_technical_authorization",
            return_value=authorization,
        ):

            result = self.check("DENY")

        self.assertEqual(
            result["final_boundary_result"][
                "boundary_checks"
            ]["technical_conditions"][
                "disposition"
            ],
            "DENY",
        )

    def test_execution_information_retrieval_failure(self):

        self.execution_provider.side_effect = OSError(
            "Execution context unavailable."
        )

        self.check("HOLD")

    def test_intervention_information_retrieval_failure(self):

        self.intervention_provider.side_effect = OSError(
            "Intervention information unavailable."
        )

        self.check("HOLD")

    def test_transaction_identifier_mismatch(self):

        self.execution_context["transaction_id"] = (
            "TX-OTHER-001"
        )

        self.check("DENY")

    def test_initial_hold_preserved(self):

        self.boundary_result["execution_disposition"] = (
            "HOLD"
        )

        result = self.check("HOLD")

        self.execution_provider.assert_not_called()
        self.intervention_provider.assert_not_called()

        self.assertIsNone(
            result["final_boundary_result"]
        )

    def test_initial_deny_preserved(self):

        self.boundary_result["execution_disposition"] = (
            "DENY"
        )

        result = self.check("DENY")

        self.execution_provider.assert_not_called()
        self.intervention_provider.assert_not_called()

        self.assertIsNone(
            result["final_boundary_result"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
