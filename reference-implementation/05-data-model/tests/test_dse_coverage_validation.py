"""Test DSE coverage against independently supplied intake records."""

import sys
import unittest

from copy import deepcopy
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

from dse_transaction import create_dse_transaction

from dse_coverage_validation import (
    validate_dse_coverage,
)


class DSECoverageTests(unittest.TestCase):

    def setUp(self):

        self.intake_records = [
            {
                "transaction_id": "TX-001",
                "parent_transaction_id": None,
            },
            {
                "transaction_id": "TX-002",
                "parent_transaction_id": None,
            },
            {
                "transaction_id": "TX-003",
                "parent_transaction_id": "TX-001",
            },
        ]

        self.transactions = [
            self.build_transaction(
                "TX-001", "CLOSED"
            ),
            self.build_transaction(
                "TX-002", "OPEN"
            ),
            self.build_transaction(
                "TX-003", "CLOSED", "TX-001"
            ),
        ]

        self.options = {
            "intake_register_id": "INTAKE-001",
            "intake_register_version": "1.0",
            "intake_scope_confirmed": True,
        }

    def build_transaction(
        self,
        transaction_id,
        status,
        parent_transaction_id=None,
    ):

        transaction = create_dse_transaction(
            transaction_id=transaction_id,
            parent_transaction_id=parent_transaction_id,
        )

        transaction["transaction_status"] = status

        return transaction

    def validate(self, **overrides):

        arguments = {
            "intake_records": self.intake_records,
            "dse_transactions": self.transactions,
            **self.options,
        }

        arguments.update(overrides)

        return validate_dse_coverage(
            **arguments
        )

    def assert_status(self, result, expected):

        self.assertEqual(
            result["coverage_status"],
            expected,
            result["issues"],
        )

        self.assertEqual(
            result["issue_count"],
            len(result["issues"]),
        )

    def assert_issue(
        self,
        result,
        issue_code,
        transaction_id=None,
    ):

        matches = [
            issue
            for issue in result["issues"]
            if issue["issue_code"] == issue_code
            and (
                transaction_id is None
                or issue["transaction_id"]
                == transaction_id
            )
        ]

        self.assertTrue(
            matches,
            result["issues"],
        )

    # --------------------------------------------------
    # Complete coverage and transaction balance
    # --------------------------------------------------

    def test_complete_coverage(self):

        result = self.validate()

        self.assert_status(result, "COMPLETE")

        self.assertEqual(
            result["issues"],
            [],
        )

        self.assertTrue(
            result["comparison_performed"]
        )

    def test_transaction_balance(self):

        result = self.validate()

        self.assertEqual(
            result["received_transaction_count"],
            3,
        )

        self.assertEqual(
            result["closed_transaction_count"],
            2,
        )

        self.assertEqual(
            result["open_transaction_count"],
            1,
        )

        self.assertTrue(
            result["transaction_balance_confirmed"]
        )

    def test_transaction_identifier_lists(self):

        result = self.validate()

        self.assertEqual(
            result["matched_transaction_ids"],
            ["TX-001", "TX-002", "TX-003"],
        )

        self.assertEqual(
            result["closed_transaction_ids"],
            ["TX-001", "TX-003"],
        )

        self.assertEqual(
            result["open_transaction_ids"],
            ["TX-002"],
        )

    def test_all_transactions_open(self):

        for transaction in self.transactions:

            transaction["transaction_status"] = "OPEN"

        result = self.validate()

        self.assert_status(result, "COMPLETE")

        self.assertEqual(
            result["open_transaction_count"],
            3,
        )

        self.assertEqual(
            result["closed_transaction_count"],
            0,
        )

    def test_all_transactions_closed(self):

        for transaction in self.transactions:

            transaction["transaction_status"] = "CLOSED"

        result = self.validate()

        self.assert_status(result, "COMPLETE")

        self.assertEqual(
            result["closed_transaction_count"],
            3,
        )

        self.assertEqual(
            result["open_transaction_count"],
            0,
        )

    def test_confirmed_empty_scope(self):

        result = self.validate(
            intake_records=[],
            dse_transactions=[],
        )

        self.assert_status(result, "COMPLETE")

        self.assertEqual(
            result["received_transaction_count"],
            0,
        )

        self.assertTrue(
            result["transaction_balance_confirmed"]
        )

    # --------------------------------------------------
    # Missing and unmatched transactions
    # --------------------------------------------------

    def test_missing_dse_transaction(self):

        self.transactions.pop()

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "MISSING_DSE_TRANSACTION",
            "TX-003",
        )

        self.assertEqual(
            result["missing_dse_transaction_ids"],
            ["TX-003"],
        )

        self.assertFalse(
            result["transaction_balance_confirmed"]
        )

    def test_all_dse_transactions_missing(self):

        result = self.validate(
            dse_transactions=[],
        )

        self.assert_status(result, "INCOMPLETE")

        self.assertEqual(
            result["missing_dse_transaction_ids"],
            ["TX-001", "TX-002", "TX-003"],
        )

    def test_dse_without_intake_record(self):

        self.transactions.append(
            self.build_transaction(
                "TX-004", "CLOSED"
            )
        )

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "DSE_WITHOUT_INTAKE_RECORD",
            "TX-004",
        )

        self.assertEqual(
            result["unmatched_dse_transaction_ids"],
            ["TX-004"],
        )

    def test_equal_counts_different_identifiers(self):

        self.transactions.pop()

        self.transactions.append(
            self.build_transaction(
                "TX-004", "CLOSED"
            )
        )

        result = self.validate()

        self.assertEqual(
            result["intake_record_count"],
            result["dse_transaction_count"],
        )

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "MISSING_DSE_TRANSACTION",
            "TX-003",
        )

        self.assert_issue(
            result,
            "DSE_WITHOUT_INTAKE_RECORD",
            "TX-004",
        )

    def test_balance_alone_does_not_prove_coverage(self):

        self.transactions.append(
            self.build_transaction(
                "TX-004", "OPEN"
            )
        )

        result = self.validate()

        self.assertTrue(
            result["transaction_balance_confirmed"]
        )

        self.assert_status(result, "INCOMPLETE")

    # --------------------------------------------------
    # Duplicate identifiers
    # --------------------------------------------------

    def test_duplicate_intake_identifier(self):

        self.intake_records.append(
            deepcopy(self.intake_records[0])
        )

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "DUPLICATE_INTAKE_TRANSACTION",
            "TX-001",
        )

        self.assertEqual(
            result["duplicate_intake_transaction_ids"],
            ["TX-001"],
        )

    def test_duplicate_dse_identifier(self):

        self.transactions.append(
            deepcopy(self.transactions[0])
        )

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "DUPLICATE_DSE_TRANSACTION",
            "TX-001",
        )

        self.assertEqual(
            result["duplicate_dse_transaction_ids"],
            ["TX-001"],
        )

    def test_duplicate_transaction_unresolved(self):

        self.transactions.append(
            deepcopy(self.transactions[0])
        )

        result = self.validate()

        self.assertIn(
            "TX-001",
            result["unresolved_transaction_ids"],
        )

        self.assertNotIn(
            "TX-001",
            result["matched_transaction_ids"],
        )

    # --------------------------------------------------
    # Parent transaction relationships
    # --------------------------------------------------

    def test_matching_parent_identifier(self):

        result = self.validate()

        self.assert_status(result, "COMPLETE")

        self.assertIn(
            "TX-003",
            result["matched_transaction_ids"],
        )

    def test_parent_identifier_mismatch(self):

        self.transactions[2][
            "parent_transaction_id"
        ] = "OTHER-PARENT"

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "PARENT_TRANSACTION_MISMATCH",
            "TX-003",
        )

    def test_intake_parent_identifier_unavailable(self):

        del self.intake_records[2][
            "parent_transaction_id"
        ]

        result = self.validate()

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "INTAKE_PARENT_IDENTIFIER_UNAVAILABLE",
            "TX-003",
        )

    # --------------------------------------------------
    # Unavailable or unconfirmed comparison scope
    # --------------------------------------------------

    def test_intake_register_unavailable(self):

        result = self.validate(
            intake_records=None,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "INTAKE_REGISTER_UNAVAILABLE",
        )

        self.assertFalse(
            result["comparison_performed"]
        )

        self.assertIsNone(
            result["received_transaction_count"]
        )

    def test_dse_collection_unavailable(self):

        result = self.validate(
            dse_transactions=None,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "DSE_COLLECTION_UNAVAILABLE",
        )

        self.assertIsNone(
            result["transaction_balance_confirmed"]
        )

    def test_intake_register_identifier_missing(self):

        result = self.validate(
            intake_register_id=None,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "INTAKE_REGISTER_IDENTIFIER_MISSING",
        )

    def test_intake_register_version_missing(self):

        result = self.validate(
            intake_register_version=None,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "INTAKE_REGISTER_VERSION_MISSING",
        )

    def test_intake_scope_unconfirmed(self):

        result = self.validate(
            intake_scope_confirmed=False,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "INTAKE_SCOPE_UNCONFIRMED",
        )

    def test_scope_confirmation_requires_boolean(self):

        result = self.validate(
            intake_scope_confirmed=1,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assertFalse(
            result["intake_scope_confirmed"]
        )

    def test_missing_transaction_unconfirmed_scope(self):

        self.transactions.pop()

        result = self.validate(
            intake_scope_confirmed=False,
        )

        self.assert_status(result, "UNDETERMINED")

        self.assert_issue(
            result,
            "MISSING_DSE_TRANSACTION",
            "TX-003",
        )

    def test_empty_unconfirmed_scope(self):

        result = self.validate(
            intake_records=[],
            dse_transactions=[],
            intake_scope_confirmed=False,
        )

        self.assert_status(result, "UNDETERMINED")

    # --------------------------------------------------
    # Invalid records and transaction states
    # --------------------------------------------------

    def test_invalid_intake_record(self):

        self.intake_records.append(None)

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_INTAKE_RECORD",
        )

    def test_invalid_intake_identifier(self):

        self.intake_records[0][
            "transaction_id"
        ] = ""

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_INTAKE_TRANSACTION_IDENTIFIER",
        )

    def test_invalid_dse_transaction(self):

        self.transactions.append(None)

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_DSE_TRANSACTION",
        )

    def test_invalid_dse_identifier(self):

        self.transactions[0][
            "transaction_id"
        ] = None

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_DSE_TRANSACTION_IDENTIFIER",
        )

    def test_invalid_dse_schema_identifier(self):

        self.transactions[0][
            "schema_id"
        ] = "UNKNOWN"

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_DSE_SCHEMA_IDENTIFIER",
            "TX-001",
        )

    def test_invalid_dse_schema_version(self):

        self.transactions[0][
            "schema_version"
        ] = "999"

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_DSE_SCHEMA_IDENTIFIER",
            "TX-001",
        )

    def test_invalid_transaction_status(self):

        self.transactions[0][
            "transaction_status"
        ] = "UNKNOWN"

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_DSE_TRANSACTION_STATUS",
            "TX-001",
        )

        self.assertIn(
            "TX-001",
            result["unresolved_transaction_ids"],
        )

    def test_operational_authorization_rejected(self):

        self.transactions[0][
            "operational_use_authorized"
        ] = True

        result = self.validate()

        self.assert_status(result, "INCOMPLETE")

        self.assert_issue(
            result,
            "INVALID_OPERATIONAL_AUTHORIZATION",
            "TX-001",
        )

    def test_incomplete_precedes_undetermined(self):

        self.transactions.append(
            deepcopy(self.transactions[0])
        )

        result = self.validate(
            intake_scope_confirmed=False,
        )

        self.assert_status(result, "INCOMPLETE")

        self.assertEqual(
            {
                issue["status"]
                for issue in result["issues"]
            },
            {"INCOMPLETE", "UNDETERMINED"},
        )

    # --------------------------------------------------
    # Preservation and assessment boundaries
    # --------------------------------------------------

    def test_intake_records_preserved(self):

        original = deepcopy(
            self.intake_records
        )

        self.validate()

        self.assertEqual(
            self.intake_records,
            original,
        )

    def test_dse_transactions_preserved(self):

        original = deepcopy(
            self.transactions
        )

        self.validate()

        self.assertEqual(
            self.transactions,
            original,
        )

    def test_intake_metadata_preserved(self):

        result = self.validate()

        self.assertEqual(
            result["intake_register_id"],
            "INTAKE-001",
        )

        self.assertEqual(
            result["intake_register_version"],
            "1.0",
        )

        self.assertIsNotNone(
            result["checked_at"]
        )

    def test_coverage_is_not_evidence_completeness(self):

        result = self.validate()

        self.assert_status(result, "COMPLETE")

        self.assertTrue(all(
            transaction["evidence_completeness"][
                "status"
            ] == "NOT_ASSESSED"
            for transaction in self.transactions
        ))

        self.assertIs(
            result["evidence_completeness_assessed"],
            False,
        )

    def test_reference_implementation_restrictions(self):

        result = self.validate()

        for field in (
            "intake_source_independence_verified",
            "intake_source_authenticity_verified",
            "evidence_completeness_assessed",
            "cryptographic_integrity_assessed",
            "independent_validation_completed",
            "execution_authorized",
            "operational_use_authorized",
        ):

            self.assertIs(
                result[field],
                False,
                field,
            )

        self.assertEqual(
            result["implementation_environment"],
            "REFERENCE_IMPLEMENTATION",
        )


if __name__ == "__main__":
    unittest.main()
