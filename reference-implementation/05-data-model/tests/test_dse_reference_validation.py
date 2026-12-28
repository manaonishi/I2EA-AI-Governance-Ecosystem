import sys
import unittest

from copy import deepcopy
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

from dse_record import (
    build_dse_record,
    build_source_reference,
    build_record_reference,
)

from dse_transaction import (
    create_dse_transaction,
    append_dse_record,
)

from dse_reference_validation import (
    validate_dse_references,
)


class DSEReferenceValidationTests(unittest.TestCase):

    def setUp(self):

        self.transaction_id = "TX-TEST-001"

        self.transaction = create_dse_transaction(
            transaction_id=self.transaction_id,
        )

        self.fact = self.build_record(
            category="FACT",
            record_id="REC-FACT-001",
        )

        self.evaluation = self.build_record(
            category="EVALUATION",
            record_id="REC-EVAL-001",
            references=[
                build_record_reference(
                    self.fact,
                    "BASED_ON",
                )
            ],
        )

        self.transaction = append_dse_record(
            self.transaction,
            self.fact,
        )

        self.transaction = append_dse_record(
            self.transaction,
            self.evaluation,
        )

    def build_record(
        self,
        category,
        record_id,
        references=None,
        transaction_id=None,
        parent_transaction_id=None,
        supersedes_record_id=None,
    ):

        if transaction_id is None:
            transaction_id = self.transaction_id

        return build_dse_record(
            transaction_id=transaction_id,
            parent_transaction_id=parent_transaction_id,
            evidence_category=category,
            record_id=record_id,
            payload={
                "test_evidence": True,
                "native_identifier": record_id,
            },
            source_references=[
                build_source_reference(
                    source_type="MODULE_OUTPUT",
                    source_identifier="TEST-SOURCE",
                    source_version="1.0",
                )
            ],
            record_references=references or [],
            supersedes_record_id=supersedes_record_id,
        )

    def validate(
        self,
        transaction=None,
        related_transactions=None,
    ):

        if transaction is None:
            transaction = self.transaction

        return validate_dse_references(
            transaction,
            related_transactions,
        )

    def assert_issue(
        self,
        result,
        issue_code,
        expected_status="INVALID",
    ):

        self.assertEqual(
            result["validation_status"],
            expected_status,
        )

        matching_issues = [
            issue
            for issue in result["issues"]
            if issue["issue_code"] == issue_code
        ]

        self.assertTrue(
            matching_issues,
            f"Expected issue not found: {issue_code}",
        )

        self.assertEqual(
            matching_issues[0]["status"],
            expected_status,
        )

    def append_record(self, record):

        self.transaction = append_dse_record(
            self.transaction,
            record,
        )

    def evaluation_reference(self):

        return self.transaction["records"][1][
            "record_references"
        ][0]

    def build_related_transaction(self):

        related_id = "TX-RELATED-001"

        related = create_dse_transaction(
            transaction_id=related_id,
        )

        related_fact = self.build_record(
            category="FACT",
            record_id="REC-RELATED-FACT-001",
            transaction_id=related_id,
        )

        related = append_dse_record(
            related,
            related_fact,
        )

        return related, related_fact

    def add_related_reference(
        self,
        related_fact,
    ):

        self.transaction["records"][1][
            "record_references"
        ].append(
            build_record_reference(
                related_fact,
                "BASED_ON",
            )
        )

    # 1. Valid evidence

    def test_valid_references(self):

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
        )

        self.assertEqual(
            result["checked_record_count"],
            2,
        )

        self.assertEqual(
            result["validated_reference_count"],
            1,
        )

        self.assertEqual(
            result["issues"],
            [],
        )

    def test_empty_transaction_reference_integrity(self):

        transaction = create_dse_transaction(
            "TX-EMPTY-001"
        )

        result = self.validate(transaction)

        self.assertEqual(
            result["validation_status"],
            "VALID",
        )

        self.assertEqual(
            result["checked_record_count"],
            0,
        )

        self.assertIs(
            result["evidence_completeness_assessed"],
            False,
        )

    # 2. Identifier validation

    def test_invalid_transaction_identifier(self):

        self.transaction["transaction_id"] = ""

        self.assert_issue(
            self.validate(),
            "INVALID_TRANSACTION_IDENTIFIER",
        )

    def test_invalid_record_identifier(self):

        self.transaction["records"][0][
            "record_id"
        ] = ""

        self.assert_issue(
            self.validate(),
            "INVALID_RECORD_IDENTIFIER",
        )

    def test_duplicate_record_identifier(self):

        self.transaction["records"].append(
            deepcopy(
                self.transaction["records"][0]
            )
        )

        self.assert_issue(
            self.validate(),
            "DUPLICATE_RECORD_IDENTIFIER",
        )

    def test_record_transaction_mismatch(self):

        self.transaction["records"][0][
            "transaction_id"
        ] = "TX-OTHER-001"

        self.assert_issue(
            self.validate(),
            "RECORD_TRANSACTION_IDENTIFIER_MISMATCH",
        )

    def test_record_parent_transaction_mismatch(self):

        self.transaction["records"][0][
            "parent_transaction_id"
        ] = "TX-PARENT-OTHER"

        self.assert_issue(
            self.validate(),
            "RECORD_PARENT_TRANSACTION_MISMATCH",
        )

    def test_self_parent_transaction(self):

        self.transaction[
            "parent_transaction_id"
        ] = self.transaction_id

        self.assert_issue(
            self.validate(),
            "SELF_PARENT_TRANSACTION",
        )

    def test_self_related_transaction(self):

        self.transaction[
            "related_transaction_ids"
        ].append(self.transaction_id)

        self.assert_issue(
            self.validate(),
            "SELF_RELATED_TRANSACTION",
        )

    def test_duplicate_related_transaction_identifier(self):

        self.transaction[
            "related_transaction_ids"
        ] = [
            "TX-RELATED-001",
            "TX-RELATED-001",
        ]

        self.assert_issue(
            self.validate(),
            "DUPLICATE_RELATED_TRANSACTION_IDENTIFIER",
        )

    # 3. Record reference validation

    def test_missing_reference_target(self):

        self.evaluation_reference()[
            "record_id"
        ] = "REC-MISSING-001"

        self.assert_issue(
            self.validate(),
            "UNRESOLVED_RECORD_REFERENCE",
        )

    def test_self_reference(self):

        self.transaction["records"][1][
            "record_references"
        ] = [
            build_record_reference(
                self.evaluation,
                "BASED_ON",
            )
        ]

        self.assert_issue(
            self.validate(),
            "SELF_REFERENCE",
        )

    def test_duplicate_reference(self):

        self.transaction["records"][1][
            "record_references"
        ].append(
            deepcopy(
                self.evaluation_reference()
            )
        )

        self.assert_issue(
            self.validate(),
            "DUPLICATE_REFERENCE",
        )

    def test_invalid_reference_relationship(self):

        self.evaluation_reference()[
            "relationship"
        ] = "UNKNOWN_RELATIONSHIP"

        self.assert_issue(
            self.validate(),
            "INVALID_REFERENCE_RELATIONSHIP",
        )

    def test_invalid_reference_fields(self):

        del self.evaluation_reference()[
            "record_id"
        ]

        self.assert_issue(
            self.validate(),
            "INVALID_REFERENCE_FIELDS",
        )

    def test_reference_category_mismatch(self):

        self.evaluation_reference()[
            "evidence_category"
        ] = "CONTENT"

        self.assert_issue(
            self.validate(),
            "REFERENCE_CATEGORY_MISMATCH",
        )

    def test_invalid_reference_category(self):

        self.evaluation_reference()[
            "evidence_category"
        ] = "UNKNOWN_CATEGORY"

        self.assert_issue(
            self.validate(),
            "INVALID_REFERENCE_CATEGORY",
        )

    def test_invalid_record_category(self):

        self.transaction["records"][0][
            "evidence_category"
        ] = "UNKNOWN_CATEGORY"

        self.assert_issue(
            self.validate(),
            "INVALID_EVIDENCE_CATEGORY",
        )

    # 4. Correction and supersession validation

    def build_correction(
        self,
        target,
        record_id,
    ):

        return self.build_record(
            category=target["evidence_category"],
            record_id=record_id,
            references=[
                build_record_reference(
                    target,
                    "SUPERSEDES",
                )
            ],
            supersedes_record_id=target["record_id"],
        )

    def test_valid_supersession(self):

        correction = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        self.append_record(correction)

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
        )

        self.assertEqual(
            result["validated_reference_count"],
            2,
        )

        self.assertEqual(
            result["checked_record_count"],
            3,
        )

    def test_valid_supersession_chain(self):

        first = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        second = self.build_correction(
            first,
            "REC-FACT-003",
        )

        self.append_record(first)
        self.append_record(second)

        self.assertEqual(
            self.validate()["validation_status"],
            "VALID",
        )

    def test_undeclared_supersession(self):

        self.evaluation_reference()[
            "relationship"
        ] = "SUPERSEDES"

        self.assert_issue(
            self.validate(),
            "UNDECLARED_SUPERSESSION",
        )

    def test_missing_supersession_reference(self):

        correction = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        self.append_record(correction)

        self.transaction["records"][-1][
            "record_references"
        ] = []

        self.assert_issue(
            self.validate(),
            "INVALID_SUPERSESSION_REFERENCE",
        )

    def test_missing_superseded_record(self):

        correction = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        self.append_record(correction)

        stored = self.transaction["records"][-1]

        stored["supersedes_record_id"] = (
            "REC-MISSING-001"
        )

        stored["record_references"][0][
            "record_id"
        ] = "REC-MISSING-001"

        self.assert_issue(
            self.validate(),
            "SUPERSEDED_RECORD_NOT_FOUND",
        )

    def test_self_supersession(self):

        self.transaction["records"][0][
            "supersedes_record_id"
        ] = self.fact["record_id"]

        self.assert_issue(
            self.validate(),
            "SELF_SUPERSESSION",
        )

    def test_supersession_category_mismatch(self):

        correction = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        self.append_record(correction)

        stored = self.transaction["records"][-1]

        stored["supersedes_record_id"] = (
            self.evaluation["record_id"]
        )

        stored["record_references"] = [
            build_record_reference(
                self.evaluation,
                "SUPERSEDES",
            )
        ]

        self.assert_issue(
            self.validate(),
            "SUPERSESSION_SCOPE_MISMATCH",
        )

    def test_circular_supersession(self):

        correction = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        self.append_record(correction)

        original = self.transaction["records"][0]

        original["supersedes_record_id"] = (
            correction["record_id"]
        )

        original["record_references"] = [
            build_record_reference(
                correction,
                "SUPERSEDES",
            )
        ]

        self.assert_issue(
            self.validate(),
            "CIRCULAR_SUPERSESSION",
        )

    # 5. Cross-transaction reference validation

    def test_valid_cross_transaction_reference(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.transaction[
            "related_transaction_ids"
        ].append(
            related["transaction_id"]
        )

        self.add_related_reference(
            related_fact
        )

        result = self.validate(
            related_transactions=[related],
        )

        self.assertEqual(
            result["validation_status"],
            "VALID",
        )

        self.assertEqual(
            result["validated_reference_count"],
            2,
        )

    def test_valid_parent_transaction_reference(self):

        parent, parent_fact = (
            self.build_related_transaction()
        )

        parent_id = parent["transaction_id"]

        self.transaction[
            "parent_transaction_id"
        ] = parent_id

        for record in self.transaction["records"]:
            record["parent_transaction_id"] = (
                parent_id
            )

        self.add_related_reference(
            parent_fact
        )

        result = self.validate(
            related_transactions=[parent],
        )

        self.assertEqual(
            result["validation_status"],
            "VALID",
        )

    def test_undeclared_cross_transaction_reference(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.add_related_reference(
            related_fact
        )

        self.assert_issue(
            self.validate(
                related_transactions=[related],
            ),
            "UNDECLARED_CROSS_TRANSACTION_REFERENCE",
        )

    def test_related_transaction_unavailable(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.transaction[
            "related_transaction_ids"
        ].append(
            related["transaction_id"]
        )

        self.add_related_reference(
            related_fact
        )

        self.assert_issue(
            self.validate(),
            "REFERENCED_TRANSACTION_UNAVAILABLE",
            expected_status="UNDETERMINED",
        )

    def test_reference_transaction_mismatch(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.transaction[
            "related_transaction_ids"
        ].append(
            related["transaction_id"]
        )

        self.evaluation_reference()[
            "transaction_id"
        ] = related["transaction_id"]

        self.assert_issue(
            self.validate(
                related_transactions=[related],
            ),
            "REFERENCE_TRANSACTION_MISMATCH",
        )

    def test_duplicate_transaction_identifier(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.assert_issue(
            self.validate(
                related_transactions=[
                    related,
                    deepcopy(related),
                ],
            ),
            "DUPLICATE_TRANSACTION_IDENTIFIER",
        )

    def test_duplicate_record_across_transactions(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        related["records"][0]["record_id"] = (
            self.fact["record_id"]
        )

        self.assert_issue(
            self.validate(
                related_transactions=[related],
            ),
            "DUPLICATE_RECORD_IDENTIFIER",
        )

    def test_cross_transaction_supersession(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.transaction[
            "related_transaction_ids"
        ].append(
            related["transaction_id"]
        )

        correction = self.build_correction(
            self.fact,
            "REC-FACT-002",
        )

        self.append_record(correction)

        stored = self.transaction["records"][-1]

        stored["supersedes_record_id"] = (
            related_fact["record_id"]
        )

        stored["record_references"] = [
            build_record_reference(
                related_fact,
                "SUPERSEDES",
            )
        ]

        self.assert_issue(
            self.validate(
                related_transactions=[related],
            ),
            "SUPERSESSION_SCOPE_MISMATCH",
        )

    # 6. Validation status precedence

    def test_invalid_overrides_undetermined(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.transaction[
            "related_transaction_ids"
        ].append(
            related["transaction_id"]
        )

        self.add_related_reference(
            related_fact
        )

        self.evaluation_reference()[
            "record_id"
        ] = "REC-MISSING-001"

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "INVALID",
        )

        self.assertGreater(
            result["invalid_issue_count"],
            0,
        )

        self.assertGreater(
            result["undetermined_issue_count"],
            0,
        )

    # 7. Evidence preservation and restrictions

    def test_validation_does_not_modify_evidence(self):

        related, related_fact = (
            self.build_related_transaction()
        )

        self.transaction[
            "related_transaction_ids"
        ].append(
            related["transaction_id"]
        )

        self.add_related_reference(
            related_fact
        )

        original_transaction = deepcopy(
            self.transaction
        )

        original_related = deepcopy(
            related
        )

        self.validate(
            related_transactions=[related],
        )

        self.assertEqual(
            self.transaction,
            original_transaction,
        )

        self.assertEqual(
            related,
            original_related,
        )

    def test_validation_restrictions(self):

        result = self.validate()

        for field in (
            "evidence_completeness_assessed",
            "evidence_coverage_assessed",
            "execution_authorized",
            "operational_use_authorized",
        ):

            self.assertIs(
                result[field],
                False,
            )

        self.assertEqual(
            result["implementation_environment"],
            "REFERENCE_IMPLEMENTATION",
        )

        self.assertEqual(
            result["validation_type"],
            "DSE_REFERENCE_INTEGRITY",
        )

        self.assertEqual(
            self.transaction[
                "evidence_completeness"
            ]["status"],
            "NOT_ASSESSED",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
