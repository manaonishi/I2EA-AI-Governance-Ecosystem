import json
import sys
import unittest
from pathlib import Path

from jsonschema import (
    Draft202012Validator,
    FormatChecker,
)
from referencing import Registry, Resource


BASE_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(BASE_DIR / "src"),
)

from dse_record import (
    build_dse_record,
    build_source_reference,
)

from dse_transaction import (
    create_dse_transaction,
    append_dse_record,
    close_dse_transaction,
)


class DSETransactionTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        architecture_dir = BASE_DIR / "architecture"

        record_schema_path = (
            architecture_dir
            / "02-dse-record-schema.json"
        )

        transaction_schema_path = (
            architecture_dir
            / "03-dse-transaction-schema.json"
        )

        with record_schema_path.open(
            encoding="utf-8"
        ) as file:
            record_schema = json.load(file)

        with transaction_schema_path.open(
            encoding="utf-8"
        ) as file:
            transaction_schema = json.load(file)

        Draft202012Validator.check_schema(
            record_schema
        )

        Draft202012Validator.check_schema(
            transaction_schema
        )

        transaction_schema["$id"] = (
            transaction_schema_path.as_uri()
        )

        registry = Registry().with_resource(
            record_schema_path.as_uri(),
            Resource.from_contents(record_schema),
        )

        cls.validator = Draft202012Validator(
            transaction_schema,
            registry=registry,
            format_checker=FormatChecker(),
        )

    def setUp(self):
        self.transaction_id = "TX-TEST-001"
        self.parent_transaction_id = "TX-TEST"

        self.transaction = create_dse_transaction(
            transaction_id=self.transaction_id,
            parent_transaction_id=(
                self.parent_transaction_id
            ),
        )

    def build_record(self, **overrides):
        arguments = {
            "transaction_id": self.transaction_id,
            "parent_transaction_id": (
                self.parent_transaction_id
            ),
            "evidence_category": "FACT",
            "payload": {
                "fact_id": "FACT-001",
                "acquisition_status": "RETRIEVED",
                "acquired_value": {
                    "status": "ACTIVE",
                },
            },
            "source_references": [
                build_source_reference(
                    source_type="MODULE_OUTPUT",
                    source_identifier="policy_binding",
                    source_version="1.0",
                )
            ],
        }

        arguments.update(overrides)

        return build_dse_record(**arguments)

    def assert_schema_valid(self, transaction):
        self.validator.validate(transaction)

    def mark_complete(self, transaction):
        transaction["evidence_completeness"] = {
            "status": "COMPLETE",
            "checked_at": transaction["updated_at"],
            "validation_configuration_id": (
                "TEST-VALIDATION-001"
            ),
            "validation_configuration_version": "1.0",
        }

        return transaction

    def test_initial_transaction(self):
        transaction = self.transaction

        self.assert_schema_valid(transaction)

        self.assertEqual(
            transaction["transaction_id"],
            self.transaction_id,
        )

        self.assertEqual(
            transaction["parent_transaction_id"],
            self.parent_transaction_id,
        )

        self.assertEqual(
            transaction["transaction_status"],
            "OPEN",
        )

        self.assertEqual(
            transaction["evidence_completeness"][
                "status"
            ],
            "NOT_ASSESSED",
        )

        self.assertEqual(transaction["records"], [])
        self.assertEqual(transaction["evidence_gaps"], [])

        self.assertEqual(
            transaction["created_at"],
            transaction["updated_at"],
        )

    def test_transaction_without_parent(self):
        transaction = create_dse_transaction(
            "TX-INDEPENDENT-001"
        )

        self.assertIsNone(
            transaction["parent_transaction_id"]
        )

        self.assert_schema_valid(transaction)

    def test_invalid_transaction_identifier(self):
        for identifier in (None, "", "   "):
            with self.subTest(identifier=identifier):
                with self.assertRaises(ValueError):
                    create_dse_transaction(identifier)

    def test_self_parent_transaction(self):
        with self.assertRaises(ValueError):
            create_dse_transaction(
                transaction_id=self.transaction_id,
                parent_transaction_id=self.transaction_id,
            )

    def test_related_transactions(self):
        related_ids = [
            "TX-RELATED-001",
            "TX-RELATED-002",
        ]

        transaction = create_dse_transaction(
            transaction_id=self.transaction_id,
            related_transaction_ids=related_ids,
        )

        self.assertEqual(
            transaction["related_transaction_ids"],
            related_ids,
        )

        related_ids.append("TX-RELATED-003")

        self.assertEqual(
            len(transaction["related_transaction_ids"]),
            2,
        )

        self.assert_schema_valid(transaction)

    def test_invalid_related_transactions(self):
        for related_ids in (
            "TX-RELATED-001",
            {},
            [None],
            [""],
            ["   "],
        ):
            with self.subTest(related_ids=related_ids):
                with self.assertRaises(ValueError):
                    create_dse_transaction(
                        transaction_id=self.transaction_id,
                        related_transaction_ids=related_ids,
                    )

    def test_duplicate_related_transactions(self):
        with self.assertRaises(ValueError):
            create_dse_transaction(
                transaction_id=self.transaction_id,
                related_transaction_ids=[
                    "TX-RELATED-001",
                    "TX-RELATED-001",
                ],
            )

    def test_self_related_transaction(self):
        with self.assertRaises(ValueError):
            create_dse_transaction(
                transaction_id=self.transaction_id,
                related_transaction_ids=[
                    self.transaction_id,
                ],
            )

    def test_append_record(self):
        record = self.build_record()

        updated = append_dse_record(
            self.transaction,
            record,
        )

        self.assertEqual(
            len(updated["records"]),
            1,
        )

        self.assertEqual(
            updated["records"][0],
            record,
        )

        self.assertEqual(
            self.transaction["records"],
            [],
        )

        self.assert_schema_valid(updated)

    def test_append_multiple_records(self):
        transaction = self.transaction

        categories = [
            "CONTENT",
            "FACT",
            "POLICY",
            "EVALUATION",
            "PROCESS",
            "DECISION_STATE",
            "AUTHORITY",
            "EXECUTION",
            "OUTCOME",
        ]

        for category in categories:
            record = self.build_record(
                evidence_category=category,
                payload={
                    "test_value": category,
                },
            )

            transaction = append_dse_record(
                transaction,
                record,
            )

        self.assertEqual(
            len(transaction["records"]),
            9,
        )

        self.assertEqual(
            [
                record["evidence_category"]
                for record in transaction["records"]
            ],
            categories,
        )

        self.assert_schema_valid(transaction)

    def test_duplicate_record_identifier(self):
        record = self.build_record()

        transaction = append_dse_record(
            self.transaction,
            record,
        )

        with self.assertRaises(ValueError):
            append_dse_record(
                transaction,
                record,
            )

        self.assertEqual(
            len(transaction["records"]),
            1,
        )

    def test_record_transaction_mismatch(self):
        record = self.build_record(
            transaction_id="TX-OTHER-001",
        )

        with self.assertRaises(ValueError):
            append_dse_record(
                self.transaction,
                record,
            )

    def test_record_parent_transaction_mismatch(self):
        record = self.build_record(
            parent_transaction_id="TX-OTHER",
        )

        with self.assertRaises(ValueError):
            append_dse_record(
                self.transaction,
                record,
            )

    def test_invalid_record_schema_identifier(self):
        record = self.build_record()

        record["schema_id"] = "INVALID"

        with self.assertRaises(ValueError):
            append_dse_record(
                self.transaction,
                record,
            )

    def test_unsupported_record_schema_version(self):
        record = self.build_record()

        record["schema_version"] = "99.0"

        with self.assertRaises(ValueError):
            append_dse_record(
                self.transaction,
                record,
            )

    def test_operational_authorization_rejected(self):
        record = self.build_record()

        record["operational_use_authorized"] = True

        with self.assertRaises(ValueError):
            append_dse_record(
                self.transaction,
                record,
            )

    def test_append_resets_evidence_assessment(self):
        transaction = append_dse_record(
            self.transaction,
            self.build_record(),
        )

        self.mark_complete(transaction)

        self.assert_schema_valid(transaction)

        updated = append_dse_record(
            transaction,
            self.build_record(),
        )

        self.assertEqual(
            updated["evidence_completeness"],
            {
                "status": "NOT_ASSESSED",
                "checked_at": None,
                "validation_configuration_id": None,
                "validation_configuration_version": None,
            },
        )

        self.assertEqual(
            transaction["evidence_completeness"][
                "status"
            ],
            "COMPLETE",
        )

        self.assert_schema_valid(updated)

    def test_close_transaction(self):
        closed = close_dse_transaction(
            self.transaction
        )

        self.assertEqual(
            closed["transaction_status"],
            "CLOSED",
        )

        self.assertEqual(
            self.transaction["transaction_status"],
            "OPEN",
        )

        self.assertEqual(
            closed["created_at"],
            self.transaction["created_at"],
        )

        self.assert_schema_valid(closed)

    def test_close_resets_evidence_assessment(self):
        transaction = append_dse_record(
            self.transaction,
            self.build_record(),
        )

        self.mark_complete(transaction)

        closed = close_dse_transaction(
            transaction
        )

        self.assertEqual(
            closed["evidence_completeness"]["status"],
            "NOT_ASSESSED",
        )

        self.assertEqual(
            transaction["evidence_completeness"]["status"],
            "COMPLETE",
        )

        self.assert_schema_valid(closed)

    def test_repeated_close(self):
        closed = close_dse_transaction(
            self.transaction
        )

        closed_again = close_dse_transaction(
            closed
        )

        self.assertEqual(
            closed_again,
            closed,
        )

        self.assertIsNot(
            closed_again,
            closed,
        )

        self.assert_schema_valid(closed_again)

    def test_append_after_close(self):
        closed = close_dse_transaction(
            self.transaction
        )

        updated = append_dse_record(
            closed,
            self.build_record(),
        )

        self.assertEqual(
            updated["transaction_status"],
            "CLOSED",
        )

        self.assertEqual(
            len(updated["records"]),
            1,
        )

        self.assertEqual(
            closed["records"],
            [],
        )

        self.assert_schema_valid(updated)

    def test_invalid_transaction_status(self):
        transaction = create_dse_transaction(
            self.transaction_id
        )

        transaction["transaction_status"] = "UNKNOWN"

        with self.assertRaises(ValueError):
            close_dse_transaction(transaction)

    def test_transaction_data_independence(self):
        record = self.build_record()

        first = append_dse_record(
            self.transaction,
            record,
        )

        second = append_dse_record(
            first,
            self.build_record(),
        )

        record["payload"][
            "acquired_value"
        ]["status"] = "INACTIVE"

        first["records"][0]["payload"][
            "acquired_value"
        ]["status"] = "MODIFIED"

        self.assertEqual(
            second["records"][0]["payload"][
                "acquired_value"
            ]["status"],
            "ACTIVE",
        )

        self.assertEqual(
            len(first["records"]),
            1,
        )

        self.assertEqual(
            len(second["records"]),
            2,
        )

        self.assert_schema_valid(second)

    def test_nested_record_schema_validation(self):
        transaction = append_dse_record(
            self.transaction,
            self.build_record(),
        )

        self.assert_schema_valid(transaction)

        transaction["records"][0][
            "evidence_category"
        ] = "INVALID_CATEGORY"

        self.assertFalse(
            self.validator.is_valid(transaction)
        )

    def test_complete_without_records_rejected(self):
        self.mark_complete(self.transaction)

        self.assertFalse(
            self.validator.is_valid(self.transaction)
        )

    def test_complete_with_open_gap_rejected(self):
        transaction = append_dse_record(
            self.transaction,
            self.build_record(),
        )

        self.mark_complete(transaction)

        transaction["evidence_gaps"].append({
            "gap_id": "GAP-001",
            "transaction_id": self.transaction_id,
            "evidence_category": "EVALUATION",
            "gap_type": "MISSING_REQUIRED_RECORD",
            "gap_status": "OPEN",
            "expected_record_id": None,
            "related_record_ids": [],
            "detected_at": transaction["updated_at"],
            "description": "Required evaluation is missing.",
            "resolved_at": None,
            "resolution_record_ids": [],
        })

        self.assertFalse(
            self.validator.is_valid(transaction)
        )

        transaction["evidence_completeness"][
            "status"
        ] = "INCOMPLETE"

        self.assert_schema_valid(transaction)

    def test_reference_implementation_restrictions(self):
        transaction = self.transaction

        self.assertEqual(
            transaction["schema_id"],
            "DSE-SCH-002",
        )

        self.assertEqual(
            transaction["schema_version"],
            "1.0",
        )

        self.assertEqual(
            transaction["data_model_id"],
            "DSE-DM-001",
        )

        self.assertEqual(
            transaction["data_model_version"],
            "1.0",
        )

        self.assertEqual(
            transaction["implementation_environment"],
            "REFERENCE_IMPLEMENTATION",
        )

        self.assertIs(
            transaction["operational_use_authorized"],
            False,
        )

        self.assert_schema_valid(transaction)


if __name__ == "__main__":
    unittest.main()
