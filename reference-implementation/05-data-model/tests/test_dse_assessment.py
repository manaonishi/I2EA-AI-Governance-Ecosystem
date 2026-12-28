"""Test DSE completeness, gap management and assessment recording."""

import sys
import unittest

from copy import deepcopy
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

import test_dse_assembly as assembly_tests

from dse_completeness_validation import (
    validate_dse_completeness,
    schema_errors,
)

from dse_evidence_gap import (
    build_evidence_gap,
    register_evidence_gap,
    register_validation_findings,
    resolve_evidence_gap,
)

from dse_assessment import assess_dse_transaction

from validate_evidence_configuration import (
    load_evidence_configuration,
)


class DSEAssessmentTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        fixture = assembly_tests.DSEAssemblyTests()
        fixture.setUpClass()

        cases = {
            "completed": (
                "01-transaction-context.json",
                "01-mock-white-response.json",
                "ALLOW",
                "ALLOW",
                "COMPLETED",
                "CLOSED",
                {},
            ),
            "held": (
                "05-noncompliant-content-context.json",
                "02-mock-gray-response.json",
                "HOLD",
                "HOLD",
                "NOT_STARTED",
                "OPEN",
                {},
            ),
            "denied": (
                "05-noncompliant-content-context.json",
                "03-mock-black-response.json",
                "DENY",
                "DENY",
                "NOT_STARTED",
                "CLOSED",
                {},
            ),
            "safe_stop": (
                "01-transaction-context.json",
                "01-mock-white-response.json",
                "ALLOW",
                "STOP",
                "SAFE_STATE",
                "CLOSED",
                {"stop_during_execution": True},
            ),
            "unconfirmed_stop": (
                "01-transaction-context.json",
                "01-mock-white-response.json",
                "ALLOW",
                "STOP",
                "STOP_UNCONFIRMED",
                "OPEN",
                {
                    "stop_during_execution": True,
                    "stop_failure": True,
                },
            ),
        }

        cls.transactions = {}

        for name, case in cases.items():

            result = fixture.run_case(
                *case[:-1],
                **case[-1],
            )

            candidates = [
                item for item in result
                if isinstance(item, dict)
                and item.get("schema_id") == "DSE-SCH-002"
            ]

            if len(candidates) != 1:
                raise AssertionError(
                    "Assembly fixture did not return one DSE transaction."
                )

            cls.transactions[name] = candidates[0]

    def setUp(self):

        self.transaction = deepcopy(
            self.transactions["completed"]
        )

        self.configuration = load_evidence_configuration()

    def validate(self, transaction=None, **kwargs):

        return validate_dse_completeness(
            self.transaction if transaction is None
            else transaction,
            configuration=self.configuration,
            **kwargs,
        )

    def record(self, category):

        return next(
            record
            for record in self.transaction["records"]
            if record["evidence_category"] == category
        )

    def assert_status(self, expected, transaction=None):

        result = self.validate(transaction)

        self.assertEqual(
            result["completeness_status"],
            expected,
            result["issues"],
        )

        self.assertEqual(
            result["issue_count"],
            len(result["issues"]),
        )

        return result

    def register_gap(self, transaction=None):

        return register_evidence_gap(
            self.transaction if transaction is None
            else transaction,
            gap_type="MISSING_REQUIRED_FIELD",
            description="Test evidence gap.",
            evidence_category="FACT",
        )

    # --------------------------------------------------
    # Completeness: supported lifecycle states
    # --------------------------------------------------

    def test_completed_execution_complete(self):

        self.assert_status("COMPLETE")

    def test_held_execution_complete(self):

        self.assert_status(
            "COMPLETE",
            self.transactions["held"],
        )

    def test_denied_execution_complete(self):

        self.assert_status(
            "COMPLETE",
            self.transactions["denied"],
        )

    def test_safe_stop_complete(self):

        self.assert_status(
            "COMPLETE",
            self.transactions["safe_stop"],
        )

    def test_unconfirmed_stop_complete(self):

        self.assert_status(
            "COMPLETE",
            self.transactions["unconfirmed_stop"],
        )

    # --------------------------------------------------
    # Completeness: missing and inconsistent evidence
    # --------------------------------------------------

    def test_missing_fact_record(self):

        record = self.record("FACT")

        self.transaction["records"].remove(record)

        self.assert_status("INCOMPLETE")

    def test_missing_policy_record(self):

        self.transaction["records"].remove(
            self.record("POLICY")
        )

        self.assert_status("INCOMPLETE")

    def test_missing_execution_record(self):

        self.transaction["records"].remove(
            self.record("EXECUTION")
        )

        self.assert_status("INCOMPLETE")

    def test_missing_outcome_record(self):

        self.transaction["records"].remove(
            self.record("OUTCOME")
        )

        self.assert_status("INCOMPLETE")

    def test_missing_process_record(self):

        self.transaction["records"].remove(
            self.record("PROCESS")
        )

        self.assert_status("INCOMPLETE")

    def test_missing_required_payload_field(self):

        del self.record("FACT")["payload"][
            "acquisition_status"
        ]

        self.assert_status("INCOMPLETE")

    def test_modified_original_payload(self):

        self.record("FACT")["payload"][
            "acquisition_status"
        ] = "MODIFIED"

        self.assert_status("INCOMPLETE")

    def test_duplicate_record(self):

        self.transaction["records"].append(
            deepcopy(self.record("FACT"))
        )

        self.assert_status("INCOMPLETE")

    def test_transaction_identifier_mismatch(self):

        self.record("FACT")["payload"][
            "transaction_id"
        ] = "OTHER-TRANSACTION"

        self.assert_status("INCOMPLETE")

    def test_unresolved_record_reference(self):

        record = next(
            record
            for record in self.transaction["records"]
            if record["record_references"]
        )

        record["record_references"][0][
            "record_id"
        ] = "NONEXISTENT-RECORD"

        self.assert_status("INCOMPLETE")

    def test_cross_record_inconsistency(self):

        self.record("OUTCOME")["payload"][
            "execution_id"
        ] = "OTHER-EXECUTION"

        self.assert_status("INCOMPLETE")

    def test_invalid_transaction_lifecycle(self):

        self.transaction[
            "transaction_status"
        ] = "OPEN"

        self.assert_status("INCOMPLETE")

    def test_missing_runtime_results(self):

        self.record("EXECUTION")["payload"][
            "runtime_results"
        ] = []

        self.assert_status("INCOMPLETE")

    def test_missing_execution_end_time(self):

        self.record("EXECUTION")["payload"][
            "ended_at"
        ] = None

        self.assert_status("INCOMPLETE")

    def test_invalid_schema(self):

        self.transaction["schema_version"] = "999"

        self.assert_status("INCOMPLETE")

    def test_invalid_configuration(self):

        self.configuration[
            "configuration_version"
        ] = "999"

        self.assert_status("UNDETERMINED")

    def test_unsupported_scenario(self):

        result = self.validate(
            scenario="UNSUPPORTED_SCENARIO"
        )

        self.assertEqual(
            result["completeness_status"],
            "UNDETERMINED",
        )

    def test_unsupported_assessment_stage(self):

        result = self.validate(
            assessment_stage="UNSUPPORTED_STAGE"
        )

        self.assertEqual(
            result["completeness_status"],
            "UNDETERMINED",
        )

    def test_validation_preserves_transaction(self):

        original = deepcopy(self.transaction)

        self.validate()

        self.assertEqual(
            self.transaction,
            original,
        )

    def test_validation_preserves_configuration(self):

        original = deepcopy(self.configuration)

        self.validate()

        self.assertEqual(
            self.configuration,
            original,
        )

    # --------------------------------------------------
    # Evidence gap management
    # --------------------------------------------------

    def test_build_evidence_gap(self):

        gap = build_evidence_gap(
            transaction_id=self.transaction[
                "transaction_id"
            ],
            gap_type="MISSING_REQUIRED_RECORD",
            description="Required record unavailable.",
            evidence_category="FACT",
        )

        self.assertEqual(
            gap["gap_status"],
            "OPEN",
        )

        self.assertIsNone(
            gap["resolved_at"]
        )

        self.assertEqual(
            gap["resolution_record_ids"],
            [],
        )

    def test_invalid_gap_type(self):

        with self.assertRaises(ValueError):

            build_evidence_gap(
                transaction_id=self.transaction[
                    "transaction_id"
                ],
                gap_type="UNKNOWN",
                description="Invalid gap.",
            )

    def test_invalid_gap_category(self):

        with self.assertRaises(ValueError):

            build_evidence_gap(
                transaction_id=self.transaction[
                    "transaction_id"
                ],
                gap_type="OTHER",
                description="Invalid category.",
                evidence_category="UNKNOWN",
            )

    def test_register_gap(self):

        result = self.register_gap()

        self.assertEqual(
            len(result["evidence_gaps"]),
            1,
        )

        self.assertEqual(
            result["evidence_gaps"][0]["gap_status"],
            "OPEN",
        )

        self.assertFalse(schema_errors(result))

    def test_register_gap_preserves_original(self):

        original = deepcopy(self.transaction)

        self.register_gap()

        self.assertEqual(
            self.transaction,
            original,
        )

    def test_duplicate_open_gap_not_registered(self):

        first = self.register_gap()

        second = self.register_gap(first)

        self.assertEqual(
            first,
            second,
        )

    def test_open_gap_prevents_complete(self):

        transaction = self.register_gap()

        self.assert_status(
            "UNDETERMINED",
            transaction,
        )

    def test_register_findings(self):

        del self.record("FACT")["payload"][
            "acquisition_status"
        ]

        validation = self.validate()

        result = register_validation_findings(
            self.transaction,
            validation,
        )

        self.assertGreater(
            len(result["evidence_gaps"]),
            0,
        )

        self.assertTrue(all(
            gap["gap_status"] == "OPEN"
            for gap in result["evidence_gaps"]
        ))

    def test_existing_gap_not_recursively_registered(self):

        transaction = self.register_gap()

        validation = self.validate(transaction)

        result = register_validation_findings(
            transaction,
            validation,
        )

        self.assertEqual(
            len(result["evidence_gaps"]),
            1,
        )

    def test_findings_transaction_mismatch(self):

        validation = self.validate()

        validation["transaction_id"] = "OTHER"

        with self.assertRaises(ValueError):

            register_validation_findings(
                self.transaction,
                validation,
            )

    def test_findings_count_mismatch(self):

        validation = self.validate()

        validation["issue_count"] += 1

        with self.assertRaises(ValueError):

            register_validation_findings(
                self.transaction,
                validation,
            )

    def test_findings_status_mismatch(self):

        validation = self.validate()

        validation[
            "completeness_status"
        ] = "INCOMPLETE"

        with self.assertRaises(ValueError):

            register_validation_findings(
                self.transaction,
                validation,
            )

    def test_resolve_gap(self):

        transaction = self.register_gap()

        gap_id = transaction["evidence_gaps"][0][
            "gap_id"
        ]

        record_id = self.record("FACT")["record_id"]

        result = resolve_evidence_gap(
            transaction,
            gap_id,
            [record_id],
        )

        gap = result["evidence_gaps"][0]

        self.assertEqual(
            gap["gap_status"],
            "RESOLVED",
        )

        self.assertIsNotNone(
            gap["resolved_at"]
        )

        self.assertEqual(
            gap["resolution_record_ids"],
            [record_id],
        )

        self.assertEqual(
            gap["gap_id"],
            gap_id,
        )

        self.assertEqual(
            transaction["evidence_gaps"][0][
                "gap_status"
            ],
            "OPEN",
        )

        self.assertFalse(schema_errors(result))

    def test_resolution_requires_evidence(self):

        transaction = self.register_gap()

        with self.assertRaises(ValueError):

            resolve_evidence_gap(
                transaction,
                transaction["evidence_gaps"][0]["gap_id"],
                [],
            )

    def test_resolution_record_must_exist(self):

        transaction = self.register_gap()

        with self.assertRaises(ValueError):

            resolve_evidence_gap(
                transaction,
                transaction["evidence_gaps"][0]["gap_id"],
                ["NONEXISTENT-RECORD"],
            )

    def test_resolved_gap_history_preserved(self):

        transaction = self.register_gap()

        gap_id = transaction["evidence_gaps"][0][
            "gap_id"
        ]

        resolved = resolve_evidence_gap(
            transaction,
            gap_id,
            [self.record("FACT")["record_id"]],
        )

        repeated = self.register_gap(resolved)

        self.assertEqual(
            len(repeated["evidence_gaps"]),
            2,
        )

        self.assertEqual(
            repeated["evidence_gaps"][0]["gap_status"],
            "RESOLVED",
        )

        self.assertEqual(
            repeated["evidence_gaps"][1]["gap_status"],
            "OPEN",
        )

        self.assertNotEqual(
            repeated["evidence_gaps"][1]["gap_id"],
            gap_id,
        )

    def test_resolution_does_not_grant_completeness(self):

        transaction = self.register_gap()

        resolved = resolve_evidence_gap(
            transaction,
            transaction["evidence_gaps"][0]["gap_id"],
            [self.record("FACT")["record_id"]],
        )

        self.assertEqual(
            resolved["evidence_completeness"]["status"],
            "NOT_ASSESSED",
        )

    # --------------------------------------------------
    # Assessment recording
    # --------------------------------------------------

    def assess(self, transaction=None):

        return assess_dse_transaction(
            self.transaction if transaction is None
            else transaction,
            configuration=self.configuration,
        )

    def test_complete_assessment_recorded(self):

        result = self.assess()

        self.assertEqual(
            result["transaction"][
                "evidence_completeness"
            ]["status"],
            "COMPLETE",
        )

        self.assertTrue(
            result["assessment_record"][
                "transaction_assessment_updated"
            ]
        )

        self.assertFalse(
            schema_errors(result["transaction"])
        )

    def test_incomplete_assessment_recorded(self):

        del self.record("FACT")["payload"][
            "acquisition_status"
        ]

        result = self.assess()

        self.assertEqual(
            result["transaction"][
                "evidence_completeness"
            ]["status"],
            "INCOMPLETE",
        )

        self.assertGreater(
            result["assessment_record"][
                "open_gap_count"
            ],
            0,
        )

    def test_undetermined_assessment_recorded(self):

        result = self.assess(
            self.register_gap()
        )

        self.assertEqual(
            result["transaction"][
                "evidence_completeness"
            ]["status"],
            "UNDETERMINED",
        )

    def test_assessment_configuration_identified(self):

        result = self.assess()

        assessment = result["assessment_record"]

        self.assertEqual(
            assessment["validation_configuration_id"],
            self.configuration["configuration_id"],
        )

        self.assertEqual(
            assessment["validation_configuration_version"],
            self.configuration["configuration_version"],
        )

        self.assertIsNotNone(
            assessment["checked_at"]
        )

    def test_assessment_preserves_original_records(self):

        result = self.assess()

        self.assertEqual(
            result["transaction"]["records"],
            self.transaction["records"],
        )

    def test_assessment_preserves_original_transaction(self):

        original = deepcopy(self.transaction)

        self.assess()

        self.assertEqual(
            self.transaction,
            original,
        )

    def test_assessment_identifiers_unique(self):

        first = self.assess()

        second = self.assess()

        self.assertNotEqual(
            first["assessment_record"]["assessment_id"],
            second["assessment_record"]["assessment_id"],
        )

    def test_previous_assessment_preserved(self):

        first = self.assess()

        second = self.assess(
            first["transaction"]
        )

        self.assertEqual(
            second["assessment_record"]["previous_assessment"],
            first["transaction"]["evidence_completeness"],
        )

    def test_reassessment_after_gap_resolution(self):

        first = self.assess(
            self.register_gap()
        )

        transaction = first["transaction"]

        resolved = resolve_evidence_gap(
            transaction,
            transaction["evidence_gaps"][0]["gap_id"],
            [self.record("FACT")["record_id"]],
        )

        second = self.assess(resolved)

        self.assertEqual(
            second["transaction"][
                "evidence_completeness"
            ]["status"],
            "COMPLETE",
        )

        self.assertEqual(
            second["transaction"][
                "evidence_gaps"
            ][0]["gap_status"],
            "RESOLVED",
        )

    def test_assessment_does_not_authorize_execution(self):

        result = self.assess()

        assessment = result["assessment_record"]

        self.assertIs(
            result["execution_authorized"],
            False,
        )

        self.assertIs(
            result["operational_use_authorized"],
            False,
        )

        self.assertIs(
            assessment["execution_authorized"],
            False,
        )

        self.assertIs(
            assessment["operational_use_authorized"],
            False,
        )

        self.assertIs(
            assessment["independent_validation_completed"],
            False,
        )

        self.assertIs(
            assessment["assessment_record_persisted"],
            False,
        )


if __name__ == "__main__":
    unittest.main()
