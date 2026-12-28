"""Tests for deterministic runtime execution control."""

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

import yaml


BASE = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE / "src"))

from runtime_execution_control import monitor_runtime_execution


class RuntimeExecutionControlTests(unittest.TestCase):

    def setUp(self):

        self.configuration = yaml.safe_load(
            (
                BASE
                / "config"
                / "01-execution-configuration.yaml"
            ).read_text(encoding="utf-8")
        )

        self.transaction_id = "TX-TEST-001"

        self.intervention_context = {
            "retrieval_status": "RETRIEVED",
            "instructions": [],
        }

        self.intervention_provider = Mock(
            side_effect=lambda: self.intervention_context
        )

        self.stop_execution = Mock(return_value=True)

        self.verify_safe_state = Mock(return_value=True)

        self.callbacks = Mock()

        self.callbacks.attach_mock(
            self.stop_execution,
            "stop_execution",
        )

        self.callbacks.attach_mock(
            self.verify_safe_state,
            "verify_safe_state",
        )

    def add_stop_instruction(self, **replacements):

        instruction = {
            "intervention_id": "INT-TEST-001",
            "transaction_id": self.transaction_id,
            "issuer_id": "ISSUER-TEST-001",
            "issuer_authorized": True,
            "action": "STOP",
            "active": True,
        }

        instruction.update(replacements)

        self.intervention_context[
            "instructions"
        ].append(instruction)

    def check(
        self,
        expected_disposition,
        expected_status,
    ):

        result = monitor_runtime_execution(
            self.configuration,
            self.transaction_id,
            self.intervention_provider,
            self.stop_execution,
            self.verify_safe_state,
        )

        self.assertEqual(
            result["transaction_id"],
            self.transaction_id,
        )

        self.assertEqual(
            result["check_type"],
            "RUNTIME_EXECUTION_CONTROL",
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

        self.intervention_provider.assert_called_once()

        return result

    def assert_no_stop(self, result):

        self.assertIs(
            result["stop_requested"],
            False,
        )

        self.assertIs(
            result["stop_confirmed"],
            False,
        )

        self.assertIs(
            result["safe_state_confirmed"],
            False,
        )

        self.assertIs(
            result["human_intervention_required"],
            False,
        )

        self.stop_execution.assert_not_called()

        self.verify_safe_state.assert_not_called()

    def assert_safe_stop(self, result):

        self.assertIs(
            result["stop_requested"],
            True,
        )

        self.assertIs(
            result["stop_confirmed"],
            True,
        )

        self.assertIs(
            result["safe_state_confirmed"],
            True,
        )

        self.assertIs(
            result["human_intervention_required"],
            False,
        )

        self.stop_execution.assert_called_once_with(
            self.transaction_id
        )

        self.verify_safe_state.assert_called_once_with(
            self.transaction_id
        )

        self.assertEqual(
            [
                item[0]
                for item in self.callbacks.mock_calls
            ],
            [
                "stop_execution",
                "verify_safe_state",
            ],
        )

    def assert_unconfirmed_stop(self, result):

        self.assertIs(
            result["stop_requested"],
            True,
        )

        self.assertIs(
            result["stop_confirmed"],
            False,
        )

        self.assertIs(
            result["safe_state_confirmed"],
            False,
        )

        self.assertIs(
            result["human_intervention_required"],
            True,
        )

        self.stop_execution.assert_called_once_with(
            self.transaction_id
        )

        self.verify_safe_state.assert_not_called()

    def assert_unconfirmed_safe_state(self, result):

        self.assertIs(
            result["stop_requested"],
            True,
        )

        self.assertIs(
            result["stop_confirmed"],
            True,
        )

        self.assertIs(
            result["safe_state_confirmed"],
            False,
        )

        self.assertIs(
            result["human_intervention_required"],
            True,
        )

        self.stop_execution.assert_called_once_with(
            self.transaction_id
        )

        self.verify_safe_state.assert_called_once_with(
            self.transaction_id
        )

    def test_no_stop_instruction(self):

        result = self.check(
            "CONTINUE",
            "IN_PROGRESS",
        )

        self.assert_no_stop(result)

    def test_authorized_stop_instruction(self):

        self.add_stop_instruction()

        result = self.check(
            "STOP",
            "SAFE_STATE",
        )

        self.assert_safe_stop(result)

        self.assertEqual(
            result["intervention_result"][
                "intervention_status"
            ],
            "ACTIVE_STOP",
        )

    def test_unauthorized_stop_instruction(self):

        self.add_stop_instruction(
            issuer_authorized=False
        )

        result = self.check(
            "CONTINUE",
            "IN_PROGRESS",
        )

        self.assert_no_stop(result)

    def test_stop_instruction_for_other_transaction(self):

        self.add_stop_instruction(
            transaction_id="TX-OTHER-001"
        )

        result = self.check(
            "CONTINUE",
            "IN_PROGRESS",
        )

        self.assert_no_stop(result)

    def test_intervention_retrieval_failure(self):

        self.intervention_provider.side_effect = OSError(
            "Intervention information unavailable."
        )

        result = self.check(
            "STOP",
            "SAFE_STATE",
        )

        self.assert_safe_stop(result)

        self.assertIn(
            {
                "stage": "INTERVENTION_CHECK",
                "error_type": "OSError",
            },
            result["errors"],
        )

    def test_unverified_intervention_information(self):

        self.add_stop_instruction(
            issuer_authorized=None
        )

        result = self.check(
            "STOP",
            "SAFE_STATE",
        )

        self.assert_safe_stop(result)

    def test_stop_execution_failure(self):

        self.add_stop_instruction()

        self.stop_execution.return_value = False

        result = self.check(
            "STOP",
            "STOP_UNCONFIRMED",
        )

        self.assert_unconfirmed_stop(result)

    def test_stop_execution_exception(self):

        self.add_stop_instruction()

        self.stop_execution.side_effect = OSError(
            "Stop execution failed."
        )

        result = self.check(
            "STOP",
            "STOP_UNCONFIRMED",
        )

        self.assert_unconfirmed_stop(result)

        self.assertIn(
            {
                "stage": "STOP_EXECUTION",
                "error_type": "OSError",
            },
            result["errors"],
        )

    def test_safe_state_verification_failure(self):

        self.add_stop_instruction()

        self.verify_safe_state.return_value = False

        result = self.check(
            "STOP",
            "STOPPED",
        )

        self.assert_unconfirmed_safe_state(result)

    def test_safe_state_verification_exception(self):

        self.add_stop_instruction()

        self.verify_safe_state.side_effect = OSError(
            "Safe state could not be verified."
        )

        result = self.check(
            "STOP",
            "STOPPED",
        )

        self.assert_unconfirmed_safe_state(result)

        self.assertIn(
            {
                "stage": "SAFE_STATE_VERIFICATION",
                "error_type": "OSError",
            },
            result["errors"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
