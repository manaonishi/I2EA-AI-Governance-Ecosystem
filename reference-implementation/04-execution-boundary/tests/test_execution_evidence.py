"""Tests for execution and outcome evidence."""

import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE / "src"))

from execution_evidence import build_execution_evidence


class ExecutionEvidenceTests(unittest.TestCase):

    def setUp(self):

        self.transaction_id = "TX-TEST-001"
        self.decision_id = "TX-TEST-001-DEC-001"
        self.authority_id = "TX-TEST-001-AUT-001"

        self.evaluation_result = {
            "transaction_id": self.transaction_id,
            "parent_transaction_id": "TX-TEST",
            "decision": {
                "transaction_id": self.transaction_id,
                "decision_id": self.decision_id,
                "decision": "ALLOW",
            },
            "authority": {
                "transaction_id": self.transaction_id,
                "decision_id": self.decision_id,
                "authority_record_id": self.authority_id,
                "existing_authority_verified": True,
            },
        }

        self.lifecycle_result = {
            "transaction_id": self.transaction_id,
            "execution_mode": "SIMULATED",
            "execution_disposition": "ALLOW",
            "execution_status": "COMPLETED",
            "started_at": "2026-03-01T01:00:00+00:00",
            "ended_at": "2026-03-01T01:00:03+00:00",
            "pre_execution_result": {
                "execution_disposition": "ALLOW",
            },
            "runtime_results": [
                {
                    "execution_disposition": "CONTINUE",
                }
            ],
            "step_results": [
                {
                    "step_number": 1,
                    "result": {
                        "status": "COMPLETED",
                        "external_action_performed": False,
                    },
                }
            ],
            "outcome": "SIMULATED_EXECUTION_COMPLETED",
            "human_intervention_required": False,
            "errors": [],
            "execution_authorized": False,
            "operational_use_authorized": False,
        }

    def build(self):

        return build_execution_evidence(
            self.evaluation_result,
            self.lifecycle_result,
        )

    def set_not_started(self, disposition):

        self.lifecycle_result.update({
            "execution_disposition": disposition,
            "execution_status": "NOT_STARTED",
            "started_at": None,
            "pre_execution_result": {
                "execution_disposition": disposition,
            },
            "runtime_results": [],
            "step_results": [],
            "outcome": "EXECUTION_NOT_PERFORMED",
        })

    def set_stopped(self, confirmed=True):

        status = (
            "SAFE_STATE"
            if confirmed
            else "STOP_UNCONFIRMED"
        )

        self.lifecycle_result.update({
            "execution_disposition": "STOP",
            "execution_status": status,
            "outcome": "EXECUTION_INTERRUPTED",
            "human_intervention_required": not confirmed,
            "runtime_results": [
                {
                    "execution_disposition": "STOP",
                    "execution_status": status,
                    "stop_requested": True,
                    "stop_confirmed": confirmed,
                    "safe_state_confirmed": confirmed,
                }
            ],
        })

    def test_normal_completion(self):

        result = self.build()

        execution = result["execution"]
        outcome = result["outcome"]

        self.assertEqual(
            execution["execution_status"],
            "COMPLETED",
        )

        self.assertEqual(
            outcome["outcome"],
            "SIMULATED_EXECUTION_COMPLETED",
        )

        self.assertEqual(
            execution["execution_id"],
            self.transaction_id + "-EXE-001",
        )

        self.assertEqual(
            outcome["outcome_id"],
            self.transaction_id + "-OUT-001",
        )

        self.assertEqual(
            outcome["execution_id"],
            execution["execution_id"],
        )

        self.assertEqual(
            execution["parent_transaction_id"],
            "TX-TEST",
        )

        for record in (execution, outcome):

            self.assertEqual(
                record["transaction_id"],
                self.transaction_id,
            )

            self.assertEqual(
                record["decision_id"],
                self.decision_id,
            )

            self.assertEqual(
                record["authority_record_id"],
                self.authority_id,
            )

            self.assertIsNotNone(
                record["recorded_at"]
            )

    def test_hold_recorded(self):

        self.evaluation_result[
            "decision"
        ]["decision"] = "HOLD"

        self.set_not_started("HOLD")

        result = self.build()

        self.assertEqual(
            result["execution"]["execution_disposition"],
            "HOLD",
        )

        self.assertEqual(
            result["execution"]["execution_status"],
            "NOT_STARTED",
        )

        self.assertIsNone(
            result["execution"]["started_at"]
        )

        self.assertEqual(
            result["execution"]["step_results"],
            [],
        )

        self.assertEqual(
            result["outcome"]["outcome"],
            "EXECUTION_NOT_PERFORMED",
        )

    def test_deny_recorded(self):

        self.evaluation_result[
            "decision"
        ]["decision"] = "DENY"

        self.set_not_started("DENY")

        result = self.build()

        self.assertEqual(
            result["execution"]["execution_disposition"],
            "DENY",
        )

        self.assertEqual(
            result["execution"]["execution_status"],
            "NOT_STARTED",
        )

        self.assertEqual(
            result["outcome"]["outcome"],
            "EXECUTION_NOT_PERFORMED",
        )

    def test_safe_stop_recorded(self):

        self.set_stopped(confirmed=True)

        result = self.build()

        execution = result["execution"]
        outcome = result["outcome"]

        self.assertEqual(
            execution["execution_disposition"],
            "STOP",
        )

        self.assertEqual(
            execution["execution_status"],
            "SAFE_STATE",
        )

        self.assertIs(
            execution["runtime_results"][-1][
                "safe_state_confirmed"
            ],
            True,
        )

        self.assertEqual(
            outcome["outcome"],
            "EXECUTION_INTERRUPTED",
        )

    def test_unconfirmed_stop_recorded(self):

        self.set_stopped(confirmed=False)

        result = self.build()

        for record in (
            result["execution"],
            result["outcome"],
        ):

            self.assertEqual(
                record["execution_status"],
                "STOP_UNCONFIRMED",
            )

            self.assertIs(
                record["human_intervention_required"],
                True,
            )

        self.assertIs(
            result["execution"]["runtime_results"][-1][
                "stop_confirmed"
            ],
            False,
        )

    def test_lifecycle_transaction_mismatch(self):

        self.lifecycle_result[
            "transaction_id"
        ] = "TX-OTHER"

        with self.assertRaises(ValueError):

            self.build()

    def test_decision_transaction_mismatch(self):

        self.evaluation_result[
            "decision"
        ]["transaction_id"] = "TX-OTHER"

        with self.assertRaises(ValueError):

            self.build()

    def test_authority_transaction_mismatch(self):

        self.evaluation_result[
            "authority"
        ]["transaction_id"] = "TX-OTHER"

        with self.assertRaises(ValueError):

            self.build()

    def test_authority_decision_mismatch(self):

        self.evaluation_result[
            "authority"
        ]["decision_id"] = "DEC-OTHER"

        with self.assertRaises(ValueError):

            self.build()

    def test_missing_authority_identifier(self):

        del self.evaluation_result[
            "authority"
        ]["authority_record_id"]

        with self.assertRaises(ValueError):

            self.build()

    def test_upstream_decision_preserved(self):

        self.set_stopped(confirmed=True)

        result = self.build()

        self.assertEqual(
            result["execution"]["upstream_decision"],
            "ALLOW",
        )

        self.assertEqual(
            result["execution"]["execution_disposition"],
            "STOP",
        )

        self.assertEqual(
            self.evaluation_result["decision"]["decision"],
            "ALLOW",
        )

    def test_evidence_independent_of_source(self):

        result = self.build()

        self.lifecycle_result[
            "pre_execution_result"
        ]["execution_disposition"] = "DENY"

        self.lifecycle_result[
            "runtime_results"
        ][0]["execution_disposition"] = "STOP"

        self.lifecycle_result[
            "step_results"
        ][0]["result"]["status"] = "UNKNOWN"

        self.lifecycle_result["errors"].append({
            "stage": "TEST",
            "error_type": "TEST_ERROR",
        })

        execution = result["execution"]

        self.assertEqual(
            execution["pre_execution_result"][
                "execution_disposition"
            ],
            "ALLOW",
        )

        self.assertEqual(
            execution["runtime_results"][0][
                "execution_disposition"
            ],
            "CONTINUE",
        )

        self.assertEqual(
            execution["step_results"][0]["result"]["status"],
            "COMPLETED",
        )

        self.assertEqual(
            execution["errors"],
            [],
        )

    def test_simulation_flags_preserved(self):

        result = self.build()

        for record in (
            result["execution"],
            result["outcome"],
        ):

            self.assertEqual(
                record["execution_mode"],
                "SIMULATED",
            )

            self.assertIs(
                record["operational_use_authorized"],
                False,
            )

        self.assertIs(
            result["execution"]["execution_authorized"],
            False,
        )

        self.assertIs(
            result["outcome"]["external_action_performed"],
            False,
        )

    def test_unsupported_execution_mode(self):

        self.lifecycle_result[
            "execution_mode"
        ] = "LIVE"

        with self.assertRaises(ValueError):

            self.build()


if __name__ == "__main__":
    unittest.main(verbosity=2)
