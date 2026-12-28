"""Test integrated DSE assessment and persistence using Project Sakura."""

import sys
import tempfile
import unittest

from copy import deepcopy
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

import test_dse_assessment as assessment_tests

from dse_assessment import assess_dse_transaction

from dse_coverage_validation import validate_dse_coverage

from validate_evidence_configuration import (
    load_evidence_configuration,
)

from dse_persistence import (
    persist_dse_transaction,
    persist_dse_assessment,
    load_dse_transaction,
    load_dse_history,
    verify_dse_store,
)


class DSEIntegratedPersistenceTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        # Reuse actual Project Sakura pipeline outputs.
        # AI evaluation uses the existing mock responses.

        assessment_tests.DSEAssessmentTests.setUpClass()

        cls.transactions = deepcopy(
            assessment_tests.DSEAssessmentTests.transactions
        )

        cls.configuration = (
            load_evidence_configuration()
        )

    def setUp(self):

        self.temporary_directory = (
            tempfile.TemporaryDirectory()
        )

        self.addCleanup(
            self.temporary_directory.cleanup
        )

        self.store = (
            Path(self.temporary_directory.name)
            / "dse-store"
        )

    def persist_case(self, case_name):

        original = deepcopy(
            self.transactions[case_name]
        )

        initial_snapshot = persist_dse_transaction(
            self.store,
            original,
        )

        assessment_result = assess_dse_transaction(
            original,
            configuration=self.configuration,
        )

        assessed_transaction = assessment_result[
            "transaction"
        ]

        assessment_record = assessment_result[
            "assessment_record"
        ]

        self.assertEqual(
            assessed_transaction[
                "evidence_completeness"
            ]["status"],
            "COMPLETE",
            assessment_record,
        )

        self.assertEqual(
            assessed_transaction["records"],
            original["records"],
        )

        assessed_snapshot = persist_dse_transaction(
            self.store,
            assessed_transaction,
        )

        saved_assessment = persist_dse_assessment(
            self.store,
            assessment_record,
        )

        transaction_id = original[
            "transaction_id"
        ]

        loaded = load_dse_transaction(
            self.store,
            transaction_id,
        )

        self.assertEqual(
            loaded,
            assessed_transaction,
        )

        history = load_dse_history(
            self.store,
            transaction_id,
        )

        self.assertEqual(
            len(history),
            3,
        )

        self.assertEqual(
            [
                entry["entry_type"]
                for entry in history
            ],
            [
                "TRANSACTION_SNAPSHOT",
                "TRANSACTION_SNAPSHOT",
                "ASSESSMENT_RECORD",
            ],
        )

        self.assertEqual(
            history[0]["payload"],
            original,
        )

        self.assertEqual(
            history[1]["payload"],
            assessed_transaction,
        )

        self.assertEqual(
            history[2]["payload"],
            assessment_record,
        )

        self.assertEqual(
            history[2]["assessment_snapshot_hash"],
            assessed_snapshot["entry_hash"],
        )

        self.assertEqual(
            assessed_snapshot["previous_entry_hash"],
            initial_snapshot["entry_hash"],
        )

        self.assertEqual(
            saved_assessment["previous_entry_hash"],
            assessed_snapshot["entry_hash"],
        )

        integrity = verify_dse_store(
            self.store,
            expected_head_hash=(
                saved_assessment["entry_hash"]
            ),
            expected_entry_count=3,
        )

        self.assertEqual(
            integrity["integrity_status"],
            "VALID",
            integrity["issues"],
        )

        self.assertEqual(
            integrity["verified_entry_count"],
            3,
        )

        self.assertTrue(
            integrity[
                "checkpoint_comparison_performed"
            ]
        )

        self.assertEqual(
            original,
            self.transactions[case_name],
        )

        for result in (
            assessment_result,
            initial_snapshot,
            assessed_snapshot,
            saved_assessment,
            integrity,
        ):

            self.assertIs(
                result["execution_authorized"],
                False,
            )

            self.assertIs(
                result["operational_use_authorized"],
                False,
            )

        return {
            "transaction": loaded,
            "assessment_record": assessment_record,
            "history": history,
            "integrity": integrity,
            "checkpoint": saved_assessment,
        }

    def evidence_payload(
        self,
        transaction,
        category,
    ):

        records = [
            record
            for record in transaction["records"]
            if record["evidence_category"] == category
        ]

        self.assertEqual(
            len(records),
            1,
        )

        return records[0]["payload"]

    def assert_lifecycle(
        self,
        transaction,
        decision,
        disposition,
        execution_status,
        transaction_status,
    ):

        decision_state = self.evidence_payload(
            transaction,
            "DECISION_STATE",
        )

        execution = self.evidence_payload(
            transaction,
            "EXECUTION",
        )

        outcome = self.evidence_payload(
            transaction,
            "OUTCOME",
        )

        self.assertEqual(
            decision_state["decision"],
            decision,
        )

        self.assertEqual(
            execution["upstream_decision"],
            decision,
        )

        self.assertEqual(
            execution["execution_disposition"],
            disposition,
        )

        self.assertEqual(
            execution["execution_status"],
            execution_status,
        )

        self.assertEqual(
            outcome["execution_disposition"],
            disposition,
        )

        self.assertEqual(
            outcome["execution_status"],
            execution_status,
        )

        self.assertEqual(
            transaction["transaction_status"],
            transaction_status,
        )

        self.assertEqual(
            execution["execution_mode"],
            "SIMULATED",
        )

        self.assertIs(
            outcome["external_action_performed"],
            False,
        )

    # --------------------------------------------------
    # Project Sakura lifecycle scenarios
    # --------------------------------------------------

    def test_completed_execution_persistence(self):

        result = self.persist_case(
            "completed"
        )

        self.assert_lifecycle(
            result["transaction"],
            "ALLOW",
            "ALLOW",
            "COMPLETED",
            "CLOSED",
        )

    def test_held_execution_persistence(self):

        result = self.persist_case(
            "held"
        )

        self.assert_lifecycle(
            result["transaction"],
            "HOLD",
            "HOLD",
            "NOT_STARTED",
            "OPEN",
        )

    def test_denied_execution_persistence(self):

        result = self.persist_case(
            "denied"
        )

        self.assert_lifecycle(
            result["transaction"],
            "DENY",
            "DENY",
            "NOT_STARTED",
            "CLOSED",
        )

    def test_safe_stop_persistence(self):

        result = self.persist_case(
            "safe_stop"
        )

        self.assert_lifecycle(
            result["transaction"],
            "ALLOW",
            "STOP",
            "SAFE_STATE",
            "CLOSED",
        )

    def test_unconfirmed_stop_persistence(self):

        result = self.persist_case(
            "unconfirmed_stop"
        )

        self.assert_lifecycle(
            result["transaction"],
            "ALLOW",
            "STOP",
            "STOP_UNCONFIRMED",
            "OPEN",
        )

        execution = self.evidence_payload(
            result["transaction"],
            "EXECUTION",
        )

        self.assertIs(
            execution["human_intervention_required"],
            True,
        )

    # --------------------------------------------------
    # Preservation of actual Project Sakura evidence
    # --------------------------------------------------

    def test_all_evidence_categories_preserved(self):

        result = self.persist_case(
            "completed"
        )

        categories = {
            record["evidence_category"]
            for record in result[
                "transaction"
            ]["records"]
        }

        self.assertEqual(
            categories,
            {
                "CONTENT",
                "FACT",
                "POLICY",
                "EVALUATION",
                "PROCESS",
                "DECISION_STATE",
                "AUTHORITY",
                "EXECUTION",
                "OUTCOME",
            },
        )

    def test_hold_does_not_imply_incomplete_evidence(self):

        result = self.persist_case(
            "held"
        )

        transaction = result["transaction"]

        self.assertEqual(
            transaction["transaction_status"],
            "OPEN",
        )

        self.assertEqual(
            transaction[
                "evidence_completeness"
            ]["status"],
            "COMPLETE",
        )

    def test_deny_does_not_imply_incomplete_evidence(self):

        result = self.persist_case(
            "denied"
        )

        transaction = result["transaction"]

        self.assertEqual(
            transaction[
                "evidence_completeness"
            ]["status"],
            "COMPLETE",
        )

        decision = self.evidence_payload(
            transaction,
            "DECISION_STATE",
        )

        self.assertEqual(
            decision["decision"],
            "DENY",
        )

    # --------------------------------------------------
    # Reassessment history
    # --------------------------------------------------

    def test_actual_reassessment_history_preserved(self):

        result = self.persist_case(
            "completed"
        )

        first_assessment = result[
            "assessment_record"
        ]

        reassessment = assess_dse_transaction(
            result["transaction"],
            configuration=self.configuration,
        )

        updated = reassessment[
            "transaction"
        ]

        second_assessment = reassessment[
            "assessment_record"
        ]

        persist_dse_transaction(
            self.store,
            updated,
        )

        checkpoint = persist_dse_assessment(
            self.store,
            second_assessment,
        )

        history = load_dse_history(
            self.store,
            updated["transaction_id"],
        )

        self.assertEqual(
            len(history),
            5,
        )

        self.assertEqual(
            history[2]["payload"],
            first_assessment,
        )

        self.assertEqual(
            history[4]["payload"],
            second_assessment,
        )

        self.assertNotEqual(
            first_assessment["assessment_id"],
            second_assessment["assessment_id"],
        )

        integrity = verify_dse_store(
            self.store,
            expected_head_hash=checkpoint["entry_hash"],
            expected_entry_count=5,
        )

        self.assertEqual(
            integrity["integrity_status"],
            "VALID",
            integrity["issues"],
        )

    # --------------------------------------------------
    # Coverage reconciliation
    # --------------------------------------------------

    def build_test_intake_register(self):

        # Test fixture supplied separately from DSE.
        # This is not an authenticated production intake log.

        return [
            {
                "transaction_id": "TX-001-1",
                "parent_transaction_id": "TX-001",
            }
        ]

    def test_persisted_transaction_coverage(self):

        result = self.persist_case(
            "completed"
        )

        coverage = validate_dse_coverage(
            self.build_test_intake_register(),
            [result["transaction"]],
            intake_register_id="SAKURA-INTAKE-TEST",
            intake_register_version="1.0",
            intake_scope_confirmed=True,
        )

        self.assertEqual(
            coverage["coverage_status"],
            "COMPLETE",
            coverage["issues"],
        )

        self.assertEqual(
            coverage["received_transaction_count"],
            1,
        )

        self.assertEqual(
            coverage["closed_transaction_count"],
            1,
        )

        self.assertEqual(
            coverage["open_transaction_count"],
            0,
        )

        self.assertTrue(
            coverage["transaction_balance_confirmed"]
        )

        self.assertIs(
            coverage["intake_source_independence_verified"],
            False,
        )

    def test_missing_transaction_detected_despite_valid_store(self):

        result = self.persist_case(
            "completed"
        )

        intake_records = (
            self.build_test_intake_register()
        )

        intake_records.append({
            "transaction_id": "TX-MISSING",
            "parent_transaction_id": None,
        })

        coverage = validate_dse_coverage(
            intake_records,
            [result["transaction"]],
            intake_register_id="SAKURA-INTAKE-TEST",
            intake_register_version="1.0",
            intake_scope_confirmed=True,
        )

        self.assertEqual(
            result["integrity"]["integrity_status"],
            "VALID",
        )

        self.assertEqual(
            result["transaction"][
                "evidence_completeness"
            ]["status"],
            "COMPLETE",
        )

        self.assertEqual(
            coverage["coverage_status"],
            "INCOMPLETE",
        )

        self.assertEqual(
            coverage["missing_dse_transaction_ids"],
            ["TX-MISSING"],
        )

    # --------------------------------------------------
    # Integrity of actual assessment history
    # --------------------------------------------------

    def test_actual_assessment_tail_deletion_detected(self):

        result = self.persist_case(
            "completed"
        )

        checkpoint = result["checkpoint"]

        (
            self.store / checkpoint["filename"]
        ).unlink()

        integrity = verify_dse_store(
            self.store,
            expected_head_hash=checkpoint["entry_hash"],
            expected_entry_count=3,
        )

        self.assertEqual(
            integrity["integrity_status"],
            "INVALID",
        )

        self.assertEqual(
            integrity["verified_entry_count"],
            2,
        )


if __name__ == "__main__":
    unittest.main()
