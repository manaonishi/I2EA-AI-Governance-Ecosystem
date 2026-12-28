"""Tests for D-4 periodic reporting."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

from periodic_reporting import build_periodic_report


START = "2026-03-01T00:00:00Z"
END = "2026-04-01T00:00:00Z"


def make_transaction(
    transaction_id="TX-001",
    state="CLOSED",
    evaluation="WHITE",
    disposition="ALLOW",
    created="2026-03-10T09:00:00Z",
    updated="2026-03-10T10:00:00Z",
):
    """Synthetic reporting fixture, not a validated DSE transaction."""

    def record(category, payload):
        return {
            "record_id": f"{transaction_id}-{category}",
            "transaction_id": transaction_id,
            "evidence_category": category,
            "recorded_at": updated,
            "supersedes_record_id": None,
            "payload": payload,
        }

    return {
        "transaction_id": transaction_id,
        "transaction_status": state,
        "created_at": created,
        "updated_at": updated,
        "operational_use_authorized": False,
        "evidence_completeness": {"status": "COMPLETE"},
        "evidence_gaps": [],
        "records": [
            record("EVALUATION", {
                "evaluation_id": f"{transaction_id}-EVL",
                "evaluation_state": evaluation,
                "evaluation_status": (
                    "PENDING_EVIDENCE"
                    if evaluation == "GRAY" else "COMPLETED"
                ),
                "applicability_state": "APPLICABLE",
            }),
            record("DECISION_STATE", {
                "decision": disposition,
            }),
            record("EXECUTION", {
                "execution_id": f"{transaction_id}-EXC",
                "execution_disposition": disposition,
                "execution_status": (
                    "COMPLETED"
                    if disposition == "ALLOW" else "NOT_STARTED"
                ),
            }),
            record("OUTCOME", {
                "outcome": (
                    "COMPLETED"
                    if disposition == "ALLOW" else "NOT_EXECUTED"
                ),
            }),
        ],
    }


def make_mapping(transaction):
    transaction_id = transaction["transaction_id"]

    def mapping(number, axis, code, occurrence, category):
        return {
            "mapping_id": f"{transaction_id}-MAP-{number}",
            "transaction_id": transaction_id,
            "mapping_rule_id": f"TEST-RULE-{number}",
            "mapping_status": "MAPPED",
            "classification_axis": axis,
            "classification_code": code,
            "occurrence_id": occurrence,
            "evidence_record_references": [
                f"{transaction_id}-{category}"
            ],
        }

    return {
        "transaction_id": transaction_id,
        "operational_use_authorized": False,
        "dictionary_id": "AIDOA-PS-001",
        "dictionary_version": "0.1",
        "mapping_configuration_id": "AIDOA-MAP-PS-001",
        "mapping_configuration_version": "0.1",
        "source_record_ids": [
            row["record_id"] for row in transaction["records"]
        ],
        "mappings": [
            mapping(
                1, "EVL", "PS-EVL-001",
                f"{transaction_id}-EVL", "EVALUATION",
            ),
            mapping(
                2, "EXC", "PS-EXC-001",
                f"{transaction_id}-EXC", "EXECUTION",
            ),
            mapping(
                3, "RSK", "PS-RSK-001",
                f"{transaction_id}-RISK", "EVALUATION",
            ),
        ],
    }


class PeriodicReportingTests(unittest.TestCase):

    def report(self, transactions, mappings=None, **kwargs):
        return build_periodic_report(
            transactions,
            [] if mappings is None else mappings,
            START,
            END,
            **kwargs,
        )

    def test_empty_report(self):
        result = self.report([])
        self.assertEqual(
            result["transaction_summary"]["supplied_transaction_count"],
            0,
        )
        self.assertEqual(
            result["evaluation_summary"]["occurrence_count"], 0
        )
        self.assertTrue(
            result["reconciliation"][
                "supplied_snapshot_balance_confirmed"
            ]
        )

    def test_transaction_balance(self):
        transactions = [
            make_transaction("TX-001"),
            make_transaction("TX-002", "OPEN", "GRAY", "HOLD"),
            make_transaction("TX-003", "CLOSED", "BLACK", "DENY"),
        ]

        result = self.report(transactions)
        summary = result["transaction_summary"]

        self.assertEqual(summary["supplied_transaction_count"], 3)
        self.assertEqual(summary["received_during_period_count"], 3)
        self.assertEqual(summary["closed_at_cutoff_count"], 2)
        self.assertEqual(summary["open_at_cutoff_count"], 1)
        self.assertEqual(summary["open_transaction_ids"], ["TX-002"])

    def test_evaluation_and_transaction_counts_are_separate(self):
        transaction = make_transaction()

        extra = deepcopy(transaction["records"][0])
        extra["record_id"] = "TX-001-EVALUATION-SECOND"
        extra["payload"]["evaluation_id"] = "TX-001-EVL-SECOND"
        extra["payload"]["evaluation_state"] = "BLACK"

        transaction["records"].append(extra)

        result = self.report([transaction])

        self.assertEqual(
            result["transaction_summary"]["supplied_transaction_count"],
            1,
        )
        self.assertEqual(
            result["evaluation_summary"]["occurrence_count"], 2
        )
        self.assertEqual(
            result["evaluation_summary"]["state_counts"],
            {"WHITE": 1, "BLACK": 1},
        )

    def test_execution_dispositions(self):
        result = self.report([
            make_transaction("TX-001"),
            make_transaction("TX-002", "OPEN", "GRAY", "HOLD"),
            make_transaction("TX-003", "CLOSED", "BLACK", "DENY"),
        ])

        self.assertEqual(
            result["execution_summary"]["disposition_counts"],
            {"ALLOW": 1, "HOLD": 1, "DENY": 1},
        )

    def test_opening_transaction_estimate(self):
        transaction = make_transaction(
            state="OPEN",
            evaluation="GRAY",
            disposition="HOLD",
            created="2026-02-20T09:00:00Z",
        )

        result = self.report([transaction])
        summary = result["transaction_summary"]

        self.assertEqual(summary["estimated_opening_count"], 1)
        self.assertEqual(summary["received_during_period_count"], 0)
        self.assertEqual(summary["open_at_cutoff_count"], 1)
        self.assertFalse(
            result["reconciliation"]["historical_period_balance_verified"]
        )

    def test_records_before_period_excluded(self):
        transaction = make_transaction(
            created="2026-02-10T09:00:00Z",
            updated="2026-02-10T10:00:00Z",
        )

        result = self.report([transaction])

        self.assertEqual(
            result["evaluation_summary"]["occurrence_count"], 0
        )
        self.assertEqual(
            result["execution_summary"]["occurrence_count"], 0
        )

    def test_period_start_inclusive(self):
        transaction = make_transaction(
            created=START,
            updated=START,
        )

        result = self.report([transaction])

        self.assertEqual(
            result["transaction_summary"]["received_during_period_count"],
            1,
        )
        self.assertEqual(
            result["evaluation_summary"]["occurrence_count"], 1
        )

    def test_period_end_exclusive(self):
        transaction = make_transaction(updated=END)

        with self.assertRaises(ValueError):
            self.report([transaction])

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            build_periodic_report([], [], END, START)

    def test_timezone_required(self):
        with self.assertRaises(ValueError):
            build_periodic_report(
                [], [], "2026-03-01T00:00:00", END
            )

    def test_duplicate_transaction_rejected(self):
        transaction = make_transaction()

        with self.assertRaises(ValueError):
            self.report([transaction, deepcopy(transaction)])

    def test_duplicate_evaluation_occurrence_rejected(self):
        transaction = make_transaction()
        extra = deepcopy(transaction["records"][0])
        extra["record_id"] = "SECOND-RECORD"

        transaction["records"].append(extra)

        with self.assertRaises(ValueError):
            self.report([transaction])

    def test_superseded_record_excluded(self):
        transaction = make_transaction()
        original = transaction["records"][0]

        replacement = deepcopy(original)
        replacement["record_id"] = "REPLACEMENT-EVALUATION"
        replacement["supersedes_record_id"] = original["record_id"]
        replacement["payload"]["evaluation_state"] = "BLACK"

        transaction["records"].append(replacement)

        result = self.report([transaction])

        self.assertEqual(
            result["evaluation_summary"]["occurrence_count"], 1
        )
        self.assertEqual(
            result["evaluation_summary"]["state_counts"],
            {"BLACK": 1},
        )

    def test_open_evidence_gap_reported(self):
        transaction = make_transaction()

        transaction["evidence_completeness"]["status"] = "INCOMPLETE"
        transaction["evidence_gaps"] = [{
            "status": "OPEN",
            "gap_type": "MISSING_REQUIRED_RECORD",
        }]

        result = self.report([transaction])

        self.assertEqual(
            result["transaction_summary"]["unresolved_transaction_ids"],
            ["TX-001"],
        )
        self.assertEqual(
            result["evidence_summary"]["open_gap_type_counts"],
            {"MISSING_REQUIRED_RECORD": 1},
        )

    def test_aidoa_counts(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)

        result = self.report([transaction], [mapping])
        summary = result["aidoa_summary"]

        self.assertEqual(summary["mapping_record_count"], 3)
        self.assertEqual(
            summary["classification_axes"]["EVL"]["code_counts"],
            {"PS-EVL-001": 1},
        )
        self.assertEqual(
            summary["classification_axes"]["RSK"]["code_counts"],
            {"PS-RSK-001": 1},
        )
        self.assertEqual(summary["unique_vigilance_event_count"], 0)

    def test_repeated_risk_mapping_not_double_counted(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)

        extra = deepcopy(mapping["mappings"][2])
        extra["mapping_id"] = "ADDITIONAL-RISK-MAPPING"

        mapping["mappings"].append(extra)

        result = self.report([transaction], [mapping])
        summary = result["aidoa_summary"]

        self.assertEqual(summary["mapping_record_count"], 4)
        self.assertEqual(
            summary["classification_axes"]["RSK"][
                "unique_occurrence_count"
            ],
            1,
        )

    def test_vigilance_event_not_double_counted(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)

        event = deepcopy(mapping["mappings"][0])
        event.update({
            "mapping_id": "EVENT-MAPPING-001",
            "classification_axis": "VIG",
            "classification_code": "PS-VIG-001",
            "occurrence_id": "EVENT-001",
            "event_id": "EVENT-001",
        })

        second = deepcopy(event)
        second["mapping_id"] = "EVENT-MAPPING-002"
        second["classification_code"] = "PS-VIG-002"

        mapping["mappings"].extend([event, second])

        result = self.report([transaction], [mapping])
        summary = result["aidoa_summary"]

        self.assertEqual(summary["unique_vigilance_event_count"], 1)
        self.assertEqual(
            summary["classification_axes"]["VIG"]["code_counts"],
            {"PS-VIG-001": 1, "PS-VIG-002": 1},
        )

    def test_unmapped_classification_not_counted(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)

        mapping["mappings"][2]["mapping_status"] = "UNDETERMINED"
        mapping["mappings"][2]["classification_code"] = None

        result = self.report([transaction], [mapping])

        self.assertEqual(
            result["aidoa_summary"]["classification_axes"]["RSK"][
                "unique_occurrence_count"
            ],
            0,
        )
        self.assertEqual(
            result["aidoa_summary"]["mapping_status_counts"][
                "UNDETERMINED"
            ],
            1,
        )

    def test_duplicate_mapping_result_rejected(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)

        with self.assertRaises(ValueError):
            self.report(
                [transaction], [mapping, deepcopy(mapping)]
            )

    def test_mixed_dictionary_versions_rejected(self):
        first = make_transaction("TX-001")
        second = make_transaction("TX-002")

        first_mapping = make_mapping(first)
        second_mapping = make_mapping(second)
        second_mapping["dictionary_version"] = "0.2"

        with self.assertRaises(ValueError):
            self.report(
                [first, second],
                [first_mapping, second_mapping],
            )

    def test_mapping_scope_mismatch_rejected(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)
        mapping["source_record_ids"].pop()

        with self.assertRaises(ValueError):
            self.report([transaction], [mapping])

    def test_missing_mapping_reported(self):
        result = self.report([make_transaction()])

        self.assertEqual(
            result["aidoa_summary"]["missing_mapping_transaction_ids"],
            ["TX-001"],
        )

    def test_no_exposure_based_rates(self):
        result = self.report([make_transaction()])

        self.assertIsNone(result["exposure"]["denominator"])
        self.assertFalse(result["exposure"]["rates_calculated"])

    def test_supplied_coverage_not_independently_verified(self):
        result = self.report(
            [make_transaction()],
            intake_coverage={"coverage_status": "COMPLETE"},
        )

        self.assertFalse(
            result["reconciliation"][
                "independent_intake_coverage_verified"
            ]
        )

    def test_no_operational_authorization(self):
        result = self.report([make_transaction()])

        for field in (
            "execution_authorized",
            "external_reporting_authorized",
            "operational_use_authorized",
            "independent_validation_completed",
            "reporting_obligation_assessed",
            "report_history_persisted",
        ):
            self.assertIs(result[field], False)

        self.assertEqual(result["review_status"], "PENDING")

    def test_input_not_modified(self):
        transaction = make_transaction()
        mapping = make_mapping(transaction)

        original_transaction = deepcopy(transaction)
        original_mapping = deepcopy(mapping)

        self.report([transaction], [mapping])

        self.assertEqual(transaction, original_transaction)
        self.assertEqual(mapping, original_mapping)

class ExpeditedReportingAggregationTests(unittest.TestCase):

    def setUp(self):
        self.start = "2026-03-01T00:00:00Z"
        self.end = "2026-04-01T00:00:00Z"

        self.initial = {
            "report_id": "D5-TEST-001",
            "report_type": "EXPEDITED_REPORT",
            "report_version": 1,
            "previous_report_id": None,
            "event_id": "EVENT-001",
            "transaction_id": "TX-001",
            "event_detected_at": "2026-03-05T09:00:00Z",
            "generated_at": "2026-03-05T10:00:00Z",
            "reportability_status": "UNDETERMINED",
            "event_status": "OPEN",
            "review_status": "PENDING",
            "unresolved_information": [
                "ADDITIONAL_INFORMATION_REQUIRED",
            ],
            "operational_use_authorized": False,
        }

    def aggregate(self, reports):
        return build_periodic_report(
            [],
            [],
            self.start,
            self.end,
            expedited_reports=reports,
        )

    def follow_up(self):
        return {
            **self.initial,
            "report_id": "D5-TEST-002",
            "report_version": 2,
            "previous_report_id": "D5-TEST-001",
            "generated_at": "2026-03-06T10:00:00Z",
            "reportability_status": "REPORTABLE",
            "unresolved_information": [],
        }

    def test_expedited_input_not_supplied(self):
        result = self.aggregate(None)
        summary = result["expedited_reporting_summary"]

        self.assertEqual(
            summary["input_status"], "NOT_SUPPLIED"
        )
        self.assertEqual(summary["unique_event_count"], 0)
        self.assertFalse(
            summary["independent_report_coverage_verified"]
        )

    def test_empty_expedited_input(self):
        result = self.aggregate([])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(summary["input_status"], "SUPPLIED")
        self.assertEqual(summary["supplied_report_count"], 0)
        self.assertEqual(summary["unique_event_count"], 0)

    def test_initial_report(self):
        result = self.aggregate([self.initial])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(summary["supplied_report_count"], 1)
        self.assertEqual(summary["unique_event_count"], 1)
        self.assertEqual(
            summary["newly_detected_event_count"], 1
        )
        self.assertEqual(
            summary["reportability_status_counts"],
            {"UNDETERMINED": 1},
        )

    def test_follow_up_not_double_counted(self):
        result = self.aggregate([
            self.follow_up(),
            self.initial,
        ])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(summary["supplied_report_count"], 2)
        self.assertEqual(
            summary["reports_generated_during_period_count"], 2
        )
        self.assertEqual(summary["unique_event_count"], 1)
        self.assertEqual(
            summary["reportability_status_counts"],
            {"REPORTABLE": 1},
        )

        event = summary["events"][0]

        self.assertEqual(event["latest_report_version"], 2)
        self.assertEqual(
            event["latest_report_id"], "D5-TEST-002"
        )
        self.assertEqual(
            event["source_report_ids"],
            ["D5-TEST-001", "D5-TEST-002"],
        )
        self.assertTrue(
            event["supplied_history_linkage_complete"]
        )

    def test_distinct_events_counted_separately(self):
        second = {
            **self.initial,
            "report_id": "D5-OTHER-001",
            "event_id": "EVENT-002",
        }

        result = self.aggregate([self.initial, second])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(summary["unique_event_count"], 2)
        self.assertEqual(summary["supplied_report_count"], 2)

    def test_carried_forward_open_event(self):
        report = {
            **self.initial,
            "event_detected_at": "2026-02-05T09:00:00Z",
            "generated_at": "2026-02-05T10:00:00Z",
        }

        result = self.aggregate([report])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(
            summary["carried_forward_event_count"], 1
        )
        self.assertEqual(
            summary["newly_detected_event_count"], 0
        )
        self.assertEqual(
            summary["reports_generated_during_period_count"], 0
        )

    def test_prior_closed_event_excluded(self):
        report = {
            **self.initial,
            "event_detected_at": "2026-02-05T09:00:00Z",
            "generated_at": "2026-02-05T10:00:00Z",
            "event_status": "CLOSED",
        }

        result = self.aggregate([report])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(summary["unique_event_count"], 0)
        self.assertEqual(summary["supplied_report_count"], 1)

    def test_prior_event_with_current_follow_up(self):
        initial = {
            **self.initial,
            "event_detected_at": "2026-02-05T09:00:00Z",
            "generated_at": "2026-02-05T10:00:00Z",
        }

        follow_up = {
            **self.follow_up(),
            "event_detected_at": initial["event_detected_at"],
            "event_status": "CLOSED",
        }

        result = self.aggregate([initial, follow_up])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(summary["unique_event_count"], 1)
        self.assertEqual(
            summary["carried_forward_event_count"], 1
        )
        self.assertEqual(
            summary["reports_generated_during_period_count"], 1
        )

    def test_future_follow_up_excluded_at_cutoff(self):
        follow_up = {
            **self.follow_up(),
            "generated_at": self.end,
        }

        result = self.aggregate([self.initial, follow_up])
        summary = result["expedited_reporting_summary"]

        self.assertEqual(
            summary["reports_generated_during_period_count"], 1
        )
        self.assertEqual(
            summary["events"][0]["latest_report_version"], 1
        )
        self.assertEqual(
            summary["reportability_status_counts"],
            {"UNDETERMINED": 1},
        )

    def test_duplicate_report_identifier_rejected(self):
        with self.assertRaises(ValueError):
            self.aggregate([self.initial, self.initial])

    def test_duplicate_event_version_rejected(self):
        duplicate = {
            **self.initial,
            "report_id": "D5-DUPLICATE",
        }

        with self.assertRaises(ValueError):
            self.aggregate([self.initial, duplicate])

    def test_event_transaction_mismatch_rejected(self):
        follow_up = {
            **self.follow_up(),
            "transaction_id": "TX-OTHER",
        }

        with self.assertRaises(ValueError):
            self.aggregate([self.initial, follow_up])

    def test_changed_detection_timestamp_rejected(self):
        follow_up = {
            **self.follow_up(),
            "event_detected_at": "2026-03-06T09:00:00Z",
        }

        with self.assertRaises(ValueError):
            self.aggregate([self.initial, follow_up])

    def test_incomplete_history_reported(self):
        result = self.aggregate([self.follow_up()])
        summary = result["expedited_reporting_summary"]

        self.assertFalse(
            summary["events"][0][
                "supplied_history_linkage_complete"
            ]
        )

        self.assertTrue(any(
            finding["code"]
            == "EXPEDITED_REPORT_HISTORY_INCOMPLETE"
            for finding in result["findings"]
        ))

    def test_missing_transaction_reported(self):
        result = self.aggregate([self.initial])

        self.assertTrue(any(
            finding["code"]
            == "EXPEDITED_REPORT_TRANSACTION_NOT_SUPPLIED"
            for finding in result["findings"]
        ))

    def test_invalid_report_chronology_rejected(self):
        report = {
            **self.initial,
            "generated_at": "2026-03-04T10:00:00Z",
        }

        with self.assertRaises(ValueError):
            self.aggregate([report])

    def test_invalid_report_version_rejected(self):
        for version in (0, -1, True, "1"):
            with self.subTest(version=version):
                report = {
                    **self.initial,
                    "report_version": version,
                }

                with self.assertRaises(ValueError):
                    self.aggregate([report])

    def test_no_reporting_authorization(self):
        result = self.aggregate([self.initial])
        summary = result["expedited_reporting_summary"]

        self.assertFalse(
            summary["independent_report_coverage_verified"]
        )
        self.assertFalse(
            summary["report_history_authenticity_verified"]
        )

        for field in (
            "execution_authorized",
            "external_reporting_authorized",
            "operational_use_authorized",
        ):
            self.assertIs(result[field], False)

if __name__ == "__main__":
    unittest.main()
