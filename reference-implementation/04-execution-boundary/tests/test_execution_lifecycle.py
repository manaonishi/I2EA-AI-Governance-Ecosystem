"""Tests for the simulated execution lifecycle."""

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml


BASE = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE / "src"))

from execution_boundary import evaluate_execution_boundary
from execution_lifecycle import run_execution_lifecycle
from simulated_execution import SimulatedExecution


class ExecutionLifecycleTests(unittest.TestCase):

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

        self.execution = SimulatedExecution(
            total_steps=3
        )

        self.execution_provider = Mock(
            side_effect=lambda: self.execution_context.copy()
        )

        self.intervention_provider = Mock(
            side_effect=lambda: self.intervention_context
        )

    def stop_context(self):

        return {
            "retrieval_status": "RETRIEVED",
            "instructions": [
                {
                    "intervention_id": "INT-TEST-001",
                    "transaction_id": self.transaction_id,
                    "issuer_id": "ISSUER-TEST-001",
                    "issuer_authorized": True,
                    "action": "STOP",
                    "active": True,
                }
            ],
        }

    def stop_after_first_step(self):

        if self.execution.completed_steps >= 1:

            return self.stop_context()

        return self.intervention_context

    def check(
        self,
        expected_disposition,
        expected_status,
        expected_outcome,
        max_steps=10,
    ):

        result = run_execution_lifecycle(
            self.configuration,
            self.evaluation_result,
            self.boundary_result,
            self.execution_provider,
            self.intervention_provider,
            self.execution,
            max_steps=max_steps,
        )

        self.assertEqual(
            result["transaction_id"],
            self.transaction_id,
        )

        self.assertEqual(
            result["execution_disposition"],
            expected_disposition,
        )

        self.assertEqual(
            result["execution_status"],
            expected_status,
        )

        self.assertEqual(
            result["outcome"],
            expected_outcome,
        )

        self.assertEqual(
            result["execution_mode"],
            "SIMULATED",
        )

        self.assertIs(
            result["execution_authorized"],
            False,
        )

        self.assertIs(
            result["operational_use_authorized"],
            False,
        )

        self.assertIsNotNone(
            result["ended_at"]
        )

        return result

    def assert_not_started(self, result):

        self.assertEqual(
            self.execution.status,
            "NOT_STARTED",
        )

        self.assertEqual(
            self.execution.completed_steps,
            0,
        )

        self.assertEqual(
            self.execution.events,
            [],
        )

        self.assertIsNone(
            result["started_at"]
        )

        self.assertEqual(
            result["runtime_results"],
            [],
        )

        self.assertEqual(
            result["step_results"],
            [],
        )

    def assert_safe_stop(self, result):

        self.assertEqual(
            self.execution.status,
            "STOPPED",
        )

        self.assertIs(
            result["human_intervention_required"],
            False,
        )

        runtime = result["runtime_results"][-1]

        self.assertIs(
            runtime["stop_requested"],
            True,
        )

        self.assertIs(
            runtime["stop_confirmed"],
            True,
        )

        self.assertIs(
            runtime["safe_state_confirmed"],
            True,
        )

        self.assertEqual(
            self.execution.events[-1]["event_type"],
            "SIMULATED_SAFE_STATE_CONFIRMED",
        )

    def test_normal_completion(self):

        result = self.check(
            "ALLOW",
            "COMPLETED",
            "SIMULATED_EXECUTION_COMPLETED",
        )

        self.assertEqual(
            self.execution.completed_steps,
            3,
        )

        self.assertEqual(
            self.execution.status,
            "COMPLETED",
        )

        self.assertEqual(
            len(result["step_results"]),
            3,
        )

        self.assertEqual(
            len(result["runtime_results"]),
            3,
        )

        self.assertIsNotNone(
            result["started_at"]
        )

        self.assertEqual(
            self.execution.events[-1]["event_type"],
            "EXECUTION_COMPLETED",
        )

        for step in result["step_results"]:

            self.assertIs(
                step["result"]["external_action_performed"],
                False,
            )

    def test_initial_hold(self):

        self.boundary_result[
            "execution_disposition"
        ] = "HOLD"

        result = self.check(
            "HOLD",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

        self.assert_not_started(result)

    def test_initial_deny(self):

        self.boundary_result[
            "execution_disposition"
        ] = "DENY"

        result = self.check(
            "DENY",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

        self.assert_not_started(result)

    def test_document_changed_before_execution(self):

        self.execution_context[
            "artifact_sha256"
        ] = "b" * 64

        result = self.check(
            "DENY",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

        self.assert_not_started(result)

    def test_stop_before_execution(self):

        self.intervention_provider.side_effect = (
            self.stop_context
        )

        result = self.check(
            "DENY",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

        self.assert_not_started(result)

    def test_stop_during_execution(self):

        self.intervention_provider.side_effect = (
            self.stop_after_first_step
        )

        result = self.check(
            "STOP",
            "SAFE_STATE",
            "EXECUTION_INTERRUPTED",
        )

        self.assert_safe_stop(result)

        self.assertEqual(
            self.execution.completed_steps,
            1,
        )

        self.assertEqual(
            len(result["step_results"]),
            1,
        )

    def test_runtime_information_retrieval_failure(self):

        def retrieve():

            if self.execution.completed_steps >= 1:

                raise OSError(
                    "Intervention information unavailable."
                )

            return self.intervention_context

        self.intervention_provider.side_effect = retrieve

        result = self.check(
            "STOP",
            "SAFE_STATE",
            "EXECUTION_INTERRUPTED",
        )

        self.assert_safe_stop(result)

        self.assertEqual(
            self.execution.completed_steps,
            1,
        )

    def test_maximum_steps_exceeded(self):

        result = self.check(
            "STOP",
            "SAFE_STATE",
            "EXECUTION_INTERRUPTED",
            max_steps=2,
        )

        self.assert_safe_stop(result)

        self.assertEqual(
            self.execution.completed_steps,
            2,
        )

        self.assertIn(
            {
                "stage": "EXECUTION_LIMIT",
                "error_type": "MAX_STEPS_EXCEEDED",
            },
            result["errors"],
        )

    def test_execution_step_exception(self):

        with patch.object(
            self.execution,
            "step",
            side_effect=RuntimeError(
                "Simulated execution failure."
            ),
        ):

            result = self.check(
                "STOP",
                "SAFE_STATE",
                "EXECUTION_INTERRUPTED",
            )

        self.assert_safe_stop(result)

        self.assertIn(
            {
                "stage": "SIMULATED_EXECUTION",
                "error_type": "RuntimeError",
            },
            result["errors"],
        )

    def test_stop_execution_failure(self):

        self.intervention_provider.side_effect = (
            self.stop_after_first_step
        )

        with patch.object(
            self.execution,
            "stop",
            return_value=False,
        ):

            result = self.check(
                "STOP",
                "STOP_UNCONFIRMED",
                "EXECUTION_INTERRUPTED",
            )

        self.assertIs(
            result["human_intervention_required"],
            True,
        )

        self.assertEqual(
            self.execution.status,
            "IN_PROGRESS",
        )

        self.assertIs(
            result["runtime_results"][-1]["stop_confirmed"],
            False,
        )

    def test_safe_state_verification_failure(self):

        self.intervention_provider.side_effect = (
            self.stop_after_first_step
        )

        with patch.object(
            self.execution,
            "verify_safe_state",
            return_value=False,
        ):

            result = self.check(
                "STOP",
                "STOPPED",
                "EXECUTION_INTERRUPTED",
            )

        self.assertIs(
            result["human_intervention_required"],
            True,
        )

        self.assertEqual(
            self.execution.status,
            "STOPPED",
        )

        self.assertIs(
            result["runtime_results"][-1]["safe_state_confirmed"],
            False,
        )

    def test_invalid_execution_configuration(self):

        result = self.check(
            "DENY",
            "NOT_STARTED",
            "INVALID_EXECUTION_CONFIGURATION",
            max_steps=0,
        )

        self.assert_not_started(result)

        self.execution_provider.assert_not_called()

        self.intervention_provider.assert_not_called()


    def test_execution_start_not_confirmed(self):

        with patch.object(
            self.execution,
            "start",
            return_value=False,
        ):

            result = self.check(
                "STOP",
                "STOP_UNCONFIRMED",
                "EXECUTION_INTERRUPTED",
            )

        self.assertIs(
            result["human_intervention_required"],
            True,
        )

        self.assertEqual(
            result["step_results"],
            [],
        )

        self.assertIn(
            {
                "stage": "EXECUTION_START",
                "error_type": "START_NOT_CONFIRMED",
            },
            result["errors"],
        )

    def test_execution_start_exception(self):

        with patch.object(
            self.execution,
            "start",
            side_effect=RuntimeError(
                "Execution start failed."
            ),
        ):

            result = self.check(
                "STOP",
                "STOP_UNCONFIRMED",
                "EXECUTION_INTERRUPTED",
            )

        self.assertIs(
            result["human_intervention_required"],
            True,
        )

        self.assertEqual(
            result["step_results"],
            [],
        )

    def test_invalid_step_response(self):

        with patch.object(
            self.execution,
            "step",
            return_value=None,
        ):

            result = self.check(
                "STOP",
                "SAFE_STATE",
                "EXECUTION_INTERRUPTED",
            )

        self.assert_safe_stop(result)

        self.assertEqual(
            result["step_results"],
            [],
        )

    def test_invalid_step_status(self):

        with patch.object(
            self.execution,
            "step",
            return_value={
                "status": "UNKNOWN",
            },
        ):

            result = self.check(
                "STOP",
                "SAFE_STATE",
                "EXECUTION_INTERRUPTED",
            )

        self.assert_safe_stop(result)

        self.assertEqual(
            result["step_results"],
            [],
        )

    def test_restart_after_stop_rejected(self):

        self.intervention_provider.side_effect = (
            self.stop_after_first_step
        )

        result = self.check(
            "STOP",
            "SAFE_STATE",
            "EXECUTION_INTERRUPTED",
        )

        self.assert_safe_stop(result)

        self.assertIs(
            self.execution.start(
                self.transaction_id
            ),
            False,
        )

        with self.assertRaises(RuntimeError):

            self.execution.step(
                self.transaction_id
            )

        self.assertEqual(
            self.execution.completed_steps,
            1,
        )

if __name__ == "__main__":
    unittest.main(verbosity=2)
