"""Test provisional AIDOA classification using Project Sakura evidence."""

import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent

sys.path.insert(0, str(BASE / "src"))
sys.path.insert(0, str(ROOT / "05-data-model" / "tests"))

import test_dse_assessment as dse_fixture

from dse_aidoa_mapping import (
    map_dse_transaction,
    condition_status,
    MAPPED,
    UNMAPPED,
    UNKNOWN,
)


class AIDOAMappingTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        dse_fixture.DSEAssessmentTests.setUpClass()
        cls.transactions = dse_fixture.DSEAssessmentTests.transactions

    def transaction(self, name="completed"):
        return deepcopy(self.transactions[name])

    def mapped(self, result, axis=None):
        return [
            row for row in result["mappings"]
            if row["mapping_status"] == MAPPED
            and (axis is None or row["classification_axis"] == axis)
        ]

    def rule(self, result, rule_id):
        return next(
            row for row in result["mappings"]
            if row["mapping_rule_id"] == rule_id
        )

    def assert_no_authority(self, result):
        for field in (
            "execution_authorized",
            "external_reporting_authorized",
            "operational_use_authorized",
            "reporting_obligation_assessed",
        ):
            self.assertIs(result[field], False)

    def test_execution_cases(self):
        cases = {
            "completed": "PS-EXC-001",
            "held": "PS-EXC-002",
            "denied": "PS-EXC-003",
            "safe_stop": "PS-EXC-004",
            "unconfirmed_stop": "PS-EXC-004",
        }

        for name, expected in cases.items():
            with self.subTest(case=name):
                result = map_dse_transaction(self.transaction(name))
                self.assertEqual(
                    [row["classification_code"]
                     for row in self.mapped(result, "EXC")],
                    [expected],
                )
                self.assert_no_authority(result)
                self.assertEqual(
                    result["reference_validation"]["validation_status"],
                    "VALID",
                )
                self.assertEqual(result["schema_findings"], [])

    def test_evaluation_states_remain_distinct(self):
        for name, expected in (
            ("completed", "PS-EVL-001"),
            ("held", "PS-EVL-002"),
            ("denied", "PS-EVL-003"),
        ):
            with self.subTest(case=name):
                result = map_dse_transaction(self.transaction(name))
                codes = {
                    row["classification_code"]
                    for row in self.mapped(result, "EVL")
                }
                self.assertIn(expected, codes)

    def test_stop_does_not_establish_safe_state(self):
        for name, expected in (
            ("safe_stop", "SAFE_STATE"),
            ("unconfirmed_stop", "STOP_UNCONFIRMED"),
        ):
            with self.subTest(case=name):
                result = map_dse_transaction(self.transaction(name))
                row = self.mapped(result, "EXC")[0]
                self.assertEqual(
                    row["preserved_fields"]["payload.execution_status"],
                    expected,
                )
                self.assertEqual(row["classification_code"], "PS-EXC-004")

    def test_no_automatic_vigilance_event(self):
        for name in self.transactions:
            with self.subTest(case=name):
                result = map_dse_transaction(self.transaction(name))
                self.assertFalse(self.mapped(result, "VIG"))
                for row in result["mappings"]:
                    if row["classification_axis"] == "VIG":
                        self.assertIsNone(row["classification_code"])
                        self.assertIsNone(row["event_id"])

    def test_risk_is_not_realized_event(self):
        result = map_dse_transaction(self.transaction("denied"))
        risks = self.mapped(result, "RSK")
        self.assertTrue(risks)
        for row in risks:
            self.assertEqual(
                row["attributes"]["risk_realization"], "NOT_ASSESSED"
            )
            self.assertEqual(row["classification_unit"], "TRANSACTION")
        self.assertFalse(self.mapped(result, "VIG"))

    def test_original_evidence_not_modified(self):
        transaction = self.transaction()
        original = deepcopy(transaction)
        map_dse_transaction(transaction)
        self.assertEqual(transaction, original)

    def test_missing_and_strict_type_conditions(self):
        condition = {"field": "value", "operator": "NOT_NULL"}
        self.assertEqual(condition_status({}, condition), UNKNOWN)
        self.assertEqual(
            condition_status({"value": None}, condition), UNMAPPED
        )
        self.assertEqual(
            condition_status({"value": False}, condition), MAPPED
        )

        condition = {
            "field": "value", "operator": "EQUALS", "value": 1
        }
        self.assertEqual(
            condition_status({"value": True}, condition), UNMAPPED
        )

    def test_missing_evaluation_state(self):
        transaction = self.transaction()
        record = next(
            row for row in transaction["records"]
            if row["evidence_category"] == "EVALUATION"
            and row["payload"].get("evaluation_state") == "WHITE"
        )
        del record["payload"]["evaluation_state"]

        result = map_dse_transaction(transaction)
        row = next(
            item for item in result["mappings"]
            if item["classification_axis"] == "EVL"
            and record["record_id"] in item["evidence_record_references"]
        )
        self.assertEqual(row["mapping_status"], UNKNOWN)
        self.assertIsNone(row["classification_code"])

    def test_invalid_reference_prevents_confirmed_mapping(self):
        transaction = self.transaction()
        transaction["records"][0]["record_references"].append({
            "record_id": "MISSING-RECORD",
            "transaction_id": transaction["transaction_id"],
            "evidence_category": "FACT",
            "relationship": "BASED_ON",
        })
        result = map_dse_transaction(transaction)
        self.assertFalse(self.mapped(result))
        self.assertTrue(all(
            row["mapping_status"] == UNKNOWN
            for row in result["mappings"]
        ))
        self.assert_no_authority(result)

    def test_invalid_persistence_prevents_confirmed_mapping(self):
        result = map_dse_transaction(
            self.transaction(),
            persistence_validation={"integrity_status": "INVALID"},
        )
        self.assertFalse(self.mapped(result))
        self.assert_no_authority(result)

    def assessment(self, transaction):
        record = next(
            row for row in transaction["records"]
            if row["evidence_category"] == "EVALUATION"
        )
        return {
            "assessment_id": "TEST-ASSESSMENT-001",
            "transaction_id": transaction["transaction_id"],
            "mapping_rule_id": "MAP-VIG-001",
            "event_id": "TEST-EVENT-001",
            "assessed_at": "2026-03-01T10:00:00Z",
            "assessment_criteria_id": "TEST-CRITERIA",
            "assessment_criteria_version": "1.0",
            "assessment_source": "SYNTHETIC_TEST",
            "rationale": "Synthetic assessment for mapping verification.",
            "evidence_record_references": [record["record_id"]],
            "requirement_states": {
                "APPLICABLE_REQUIREMENT_IDENTIFIED": "CONFIRMED",
                "ACTUAL_DEPARTURE_CONFIRMED": "CONFIRMED",
                "SUPPORTING_EVIDENCE_AVAILABLE": "CONFIRMED",
            },
        }

    def test_complete_assessment_maps_event(self):
        transaction = self.transaction("denied")
        assessment = self.assessment(transaction)
        result = map_dse_transaction(
            transaction, assessments=[assessment]
        )
        row = self.rule(result, "MAP-VIG-001")
        self.assertEqual(row["mapping_status"], MAPPED)
        self.assertEqual(row["classification_code"], "PS-VIG-001")
        self.assertEqual(row["event_id"], assessment["event_id"])
        self.assert_no_authority(result)

    def test_missing_assessment_evidence(self):
        transaction = self.transaction("denied")
        assessment = self.assessment(transaction)
        assessment["evidence_record_references"] = ["MISSING-RECORD"]
        result = map_dse_transaction(
            transaction, assessments=[assessment]
        )
        self.assertEqual(
            self.rule(result, "MAP-VIG-001")["mapping_status"], UNKNOWN
        )

    def test_unconfirmed_assessment(self):
        transaction = self.transaction("denied")
        assessment = self.assessment(transaction)
        assessment["requirement_states"][
            "ACTUAL_DEPARTURE_CONFIRMED"
        ] = "NOT_CONFIRMED"
        result = map_dse_transaction(
            transaction, assessments=[assessment]
        )
        self.assertEqual(
            self.rule(result, "MAP-VIG-001")["mapping_status"], UNMAPPED
        )

    def test_multiple_assessments_not_silently_selected(self):
        transaction = self.transaction("denied")
        first = self.assessment(transaction)
        second = deepcopy(first)
        second["assessment_id"] = "TEST-ASSESSMENT-002"
        result = map_dse_transaction(
            transaction, assessments=[first, second]
        )
        self.assertEqual(
            self.rule(result, "MAP-VIG-001")["mapping_status"], UNKNOWN
        )

    def test_mapping_counts_and_occurrence_identifiers(self):
        transaction = self.transaction()
        first = map_dse_transaction(transaction)
        second = map_dse_transaction(transaction)
        rows = first["mappings"]
        ids = {row["mapping_id"] for row in rows}

        self.assertEqual(len(ids), len(rows))
        self.assertEqual(
            first["mapping_counts"],
            dict(Counter(row["mapping_status"] for row in rows)),
        )
        self.assertGreater(len(rows), 1)
        self.assertEqual(
            {row["transaction_id"] for row in rows},
            {transaction["transaction_id"]},
        )

        def occurrences(result):
            return {
                (
                    row["classification_axis"],
                    row["classification_code"],
                    row["occurrence_id"],
                )
                for row in self.mapped(result)
            }

        self.assertEqual(occurrences(first), occurrences(second))
        self.assertTrue(all(
            row["occurrence_id"] and row["evidence_record_references"]
            for row in self.mapped(first)
        ))
        self.assertTrue(ids.isdisjoint(
            {row["mapping_id"] for row in second["mappings"]}
        ))


if __name__ == "__main__":
    unittest.main()
