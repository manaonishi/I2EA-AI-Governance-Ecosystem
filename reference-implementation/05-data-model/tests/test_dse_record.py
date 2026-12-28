import json
import sys
import unittest
from pathlib import Path

from jsonschema import (
    Draft202012Validator,
    FormatChecker,
)


BASE_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(BASE_DIR / "src"),
)

from dse_record import (
    EVIDENCE_CATEGORIES,
    build_source_reference,
    build_record_reference,
    build_dse_record,
)


class DSERecordTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        schema_path = (
            BASE_DIR
            / "architecture"
            / "02-dse-record-schema.json"
        )

        with schema_path.open(
            encoding="utf-8"
        ) as file:
            schema = json.load(file)

        Draft202012Validator.check_schema(schema)

        cls.validator = Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        )

    def setUp(self):
        self.transaction_id = "TX-TEST-001"
        self.parent_transaction_id = "TX-TEST"

        self.payload = {
            "transaction_id": self.transaction_id,
            "parent_transaction_id": (
                self.parent_transaction_id
            ),
            "fact_id": "FACT-001",
            "acquisition_status": "RETRIEVED",
            "acquired_value": {
                "employee_id": "EMP-001",
                "status": "ACTIVE",
            },
        }

        self.source_references = [
            build_source_reference(
                source_type="MODULE_OUTPUT",
                source_identifier="policy_binding",
                source_version="1.0",
            )
        ]

    def build_record(self, **overrides):
        arguments = {
            "transaction_id": self.transaction_id,
            "parent_transaction_id": (
                self.parent_transaction_id
            ),
            "evidence_category": "FACT",
            "payload": self.payload,
            "source_references": (
                self.source_references
            ),
        }

        arguments.update(overrides)

        return build_dse_record(**arguments)

    def assert_schema_valid(self, record):
        self.validator.validate(record)

    def test_valid_record(self):
        record = self.build_record()

        self.assert_schema_valid(record)

        self.assertEqual(
            record["transaction_id"],
            self.transaction_id,
        )

        self.assertEqual(
            record["parent_transaction_id"],
            self.parent_transaction_id,
        )

        self.assertEqual(
            record["evidence_category"],
            "FACT",
        )

        self.assertEqual(
            record["payload"],
            self.payload,
        )

    def test_all_evidence_categories(self):
        expected_categories = {
            "CONTENT",
            "FACT",
            "POLICY",
            "EVALUATION",
            "PROCESS",
            "DECISION_STATE",
            "AUTHORITY",
            "EXECUTION",
            "OUTCOME",
        }

        self.assertEqual(
            EVIDENCE_CATEGORIES,
            expected_categories,
        )

        for category in expected_categories:
            with self.subTest(category=category):
                record = self.build_record(
                    evidence_category=category,
                    payload={
                        "transaction_id": (
                            self.transaction_id
                        ),
                        "test_value": category,
                    },
                )

                self.assert_schema_valid(record)

                self.assertEqual(
                    record["evidence_category"],
                    category,
                )

    def test_generated_record_identifiers(self):
        records = [
            self.build_record()
            for _ in range(20)
        ]

        identifiers = {
            record["record_id"]
            for record in records
        }

        self.assertEqual(
            len(identifiers),
            len(records),
        )

        for record in records:
            self.assertTrue(
                record["record_id"].startswith(
                    "TX-TEST-001-DSE-FACT-"
                )
            )

            self.assert_schema_valid(record)

    def test_explicit_record_identifier(self):
        record = self.build_record(
            record_id="DSE-TEST-001",
        )

        self.assertEqual(
            record["record_id"],
            "DSE-TEST-001",
        )

        self.assert_schema_valid(record)

    def test_missing_transaction_identifier(self):
        for value in (None, "", "   "):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.build_record(
                        transaction_id=value,
                    )

    def test_payload_transaction_mismatch(self):
        payload = dict(self.payload)

        payload["transaction_id"] = (
            "TX-OTHER-001"
        )

        with self.assertRaises(ValueError):
            self.build_record(payload=payload)

    def test_payload_parent_transaction_mismatch(self):
        payload = dict(self.payload)

        payload["parent_transaction_id"] = (
            "TX-OTHER"
        )

        with self.assertRaises(ValueError):
            self.build_record(payload=payload)

    def test_self_parent_transaction(self):
        with self.assertRaises(ValueError):
            self.build_record(
                parent_transaction_id=(
                    self.transaction_id
                ),
            )

    def test_invalid_evidence_category(self):
        with self.assertRaises(ValueError):
            self.build_record(
                evidence_category="UNKNOWN",
            )

    def test_invalid_payload(self):
        for payload in (None, {}, [], "invalid"):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    self.build_record(
                        payload=payload,
                    )

    def test_missing_source_references(self):
        for references in (None, [], {}):
            with self.subTest(references=references):
                with self.assertRaises(ValueError):
                    self.build_record(
                        source_references=references,
                    )

    def test_source_reference(self):
        reference = build_source_reference(
            source_type="CONTENT_ARTIFACT",
            source_identifier="DOC-001",
            source_version="1.0",
            source_hash="a" * 64,
        )

        record = self.build_record(
            source_references=[reference],
        )

        self.assert_schema_valid(record)

        self.assertEqual(
            record["source_references"][0],
            reference,
        )

    def test_record_reference(self):
        fact_record = self.build_record()

        reference = build_record_reference(
            fact_record,
            "BASED_ON",
        )

        evaluation_record = self.build_record(
            evidence_category="EVALUATION",
            payload={
                "evaluation_id": "EVR-001",
                "evaluation_state": "WHITE",
            },
            record_references=[reference],
        )

        self.assert_schema_valid(
            evaluation_record
        )

        self.assertEqual(
            reference["record_id"],
            fact_record["record_id"],
        )

        self.assertEqual(
            reference["evidence_category"],
            "FACT",
        )

        self.assertEqual(
            evaluation_record[
                "record_references"
            ][0],
            reference,
        )

    def test_self_reference(self):
        reference = {
            "record_id": "DSE-TEST-001",
            "transaction_id": self.transaction_id,
            "evidence_category": "FACT",
            "relationship": "REFERENCES",
        }

        with self.assertRaises(ValueError):
            self.build_record(
                record_id="DSE-TEST-001",
                record_references=[reference],
            )

    def test_self_supersession(self):
        with self.assertRaises(ValueError):
            self.build_record(
                record_id="DSE-TEST-001",
                supersedes_record_id=(
                    "DSE-TEST-001"
                ),
            )

    def test_valid_supersession(self):
        original = self.build_record()

        reference = build_record_reference(
            original,
            "SUPERSEDES",
        )

        corrected_payload = dict(self.payload)

        corrected_payload["acquisition_status"] = (
            "UNVERIFIED"
        )

        corrected = self.build_record(
            payload=corrected_payload,
            record_references=[reference],
            supersedes_record_id=(
                original["record_id"]
            ),
        )

        self.assert_schema_valid(original)
        self.assert_schema_valid(corrected)

        self.assertNotEqual(
            original["record_id"],
            corrected["record_id"],
        )

        self.assertEqual(
            corrected["supersedes_record_id"],
            original["record_id"],
        )

        self.assertEqual(
            original["payload"][
                "acquisition_status"
            ],
            "RETRIEVED",
        )

        self.assertEqual(
            corrected["payload"][
                "acquisition_status"
            ],
            "UNVERIFIED",
        )

    def test_missing_supersession_reference(self):
        original = self.build_record()

        with self.assertRaises(ValueError):
            self.build_record(
                supersedes_record_id=(
                    original["record_id"]
                ),
            )

    def test_invalid_supersession_reference(self):
        original = self.build_record()

        reference = build_record_reference(
            original,
            "REFERENCES",
        )

        with self.assertRaises(ValueError):
            self.build_record(
                record_references=[reference],
                supersedes_record_id=(
                    original["record_id"]
                ),
            )

    def test_record_data_independence(self):
        original = self.build_record()

        reference = build_record_reference(
            original,
            "BASED_ON",
        )

        record = self.build_record(
            record_references=[reference],
        )

        self.payload[
            "acquired_value"
        ]["status"] = "INACTIVE"

        self.source_references[0][
            "source_identifier"
        ] = "modified_source"

        reference["relationship"] = (
            "RELATED_TO"
        )

        self.assertEqual(
            record["payload"][
                "acquired_value"
            ]["status"],
            "ACTIVE",
        )

        self.assertEqual(
            record["source_references"][0][
                "source_identifier"
            ],
            "policy_binding",
        )

        self.assertEqual(
            record["record_references"][0][
                "relationship"
            ],
            "BASED_ON",
        )

        self.assert_schema_valid(record)

    def test_reference_implementation_restrictions(self):
        record = self.build_record()

        self.assertEqual(
            record["schema_id"],
            "DSE-SCH-001",
        )

        self.assertEqual(
            record["schema_version"],
            "1.0",
        )

        self.assertEqual(
            record["implementation_environment"],
            "REFERENCE_IMPLEMENTATION",
        )

        self.assertIs(
            record["operational_use_authorized"],
            False,
        )

        self.assert_schema_valid(record)


if __name__ == "__main__":
    unittest.main()
