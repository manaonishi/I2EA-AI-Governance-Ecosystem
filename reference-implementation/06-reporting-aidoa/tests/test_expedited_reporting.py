"""Tests for D-5 expedited reporting."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "src"))

from expedited_reporting import build_expedited_report


class ExpeditedReportingTests(unittest.TestCase):

    def setUp(self):
        self.transaction = {
            "transaction_id": "TX-001",
            "operational_use_authorized": False,
            "records": [
                {
                    "record_id": "REC-001",
                    "transaction_id": "TX-001",
                    "evidence_category": "EVALUATION",
                    "payload": {
                        "evaluation_state": "BLACK",
                    },
                },
                {
                    "record_id": "REC-002",
                    "transaction_id": "TX-001",
                    "evidence_category": "EXECUTION",
                    "payload": {
                        "execution_disposition": "STOP",
                        "execution_status": "SAFE_STATE",
                    },
                },
            ],
        }

        self.event = {
            "event_id": "EVENT-001",
            "transaction_id": "TX-001",
            "source": "HUMAN_VIGILANCE",
            "detected_at": "2026-03-01T09:00:00Z",
            "description": "Synthetic candidate event.",
            "evidence_record_references": ["REC-001", "REC-002"],
            "applicable_reporting_deadline":
                "2026-03-02T09:00:00Z",
        }

        self.criteria = {
            "criteria_id": "TEST-CRITERIA-001",
            "criteria_version": "0.1",
            "required_conditions": [
                "SIGNIFICANT_EVENT_CONFIRMED",
                "REPORTING_THRESHOLD_SATISFIED",
            ],
            "responsible_authority": "TEST-REPORTING-AUTHORITY",
            "escalation_authority": "TEST-REVIEW-AUTHORITY",
            "operational_use_authorized": False,
        }

        self.assessment = {
            "assessment_id": "ASSESS-001",
            "event_id": "EVENT-001",
            "transaction_id": "TX-001",
            "criteria_id": "TEST-CRITERIA-001",
            "criteria_version": "0.1",
            "assessment_source": "SYNTHETIC_TEST",
            "assessed_at": "2026-03-01T10:00:00Z",
            "rationale": "Synthetic reporting assessment.",
            "criteria_applicability": "APPLICABLE",
            "condition_states": {
                "SIGNIFICANT_EVENT_CONFIRMED": "CONFIRMED",
                "REPORTING_THRESHOLD_SATISFIED": "CONFIRMED",
            },
            "evidence_record_references": ["REC-001", "REC-002"],
        }

    def report(self, **kwargs):
        arguments = {
            "transaction": self.transaction,
            "event": self.event,
            "criteria": self.criteria,
            "assessment": self.assessment,
        }
        arguments.update(kwargs)
        return build_expedited_report(**arguments)

    def test_reportable_event(self):
        result = self.report()

        self.assertEqual(
            result["reportability_status"], "REPORTABLE"
        )
        self.assertTrue(result["human_review_required"])
        self.assertTrue(result["escalation_required"])
        self.assertEqual(result["submission_status"], "NOT_SUBMITTED")

    def test_not_reportable_event(self):
        self.assessment["condition_states"][
            "REPORTING_THRESHOLD_SATISFIED"
        ] = "NOT_CONFIRMED"

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "NOT_REPORTABLE"
        )
        self.assertFalse(result["escalation_required"])
        self.assertTrue(result["human_review_required"])
        self.assertEqual(result["event_status"], "OPEN")

    def test_undetermined_condition(self):
        self.assessment["condition_states"][
            "REPORTING_THRESHOLD_SATISFIED"
        ] = "UNDETERMINED"

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertTrue(result["escalation_required"])

    def test_missing_condition(self):
        del self.assessment["condition_states"][
            "REPORTING_THRESHOLD_SATISFIED"
        ]

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertIn(
            "REPORTING_CONDITIONS_UNDETERMINED",
            result["unresolved_information"],
        )

    def test_not_applicable_criteria(self):
        self.assessment["criteria_applicability"] = "NOT_APPLICABLE"

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "NOT_REPORTABLE"
        )

    def test_undetermined_applicability(self):
        self.assessment["criteria_applicability"] = "UNDETERMINED"

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )

    def test_black_and_stop_do_not_establish_reportability(self):
        result = self.report(assessment=None)

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertIn(
            "SIGNIFICANCE_ASSESSMENT_MISSING",
            result["unresolved_information"],
        )
        self.assertTrue(result["escalation_required"])

    def test_missing_event_evidence(self):
        self.event["evidence_record_references"] = []

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertIn(
            "EVENT_EVIDENCE_UNVERIFIED",
            result["unresolved_information"],
        )

    def test_invalid_assessment_reference(self):
        self.assessment["evidence_record_references"] = [
            "MISSING-RECORD"
        ]

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertIn(
            "ASSESSMENT_EVIDENCE_UNVERIFIED",
            result["unresolved_information"],
        )

    def test_missing_assessment_rationale(self):
        del self.assessment["rationale"]

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertIn(
            "ASSESSMENT_METADATA_MISSING:rationale",
            result["unresolved_information"],
        )

    def test_assessment_before_detection(self):
        self.assessment["assessed_at"] = "2026-03-01T08:00:00Z"

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "UNDETERMINED"
        )
        self.assertIn(
            "ASSESSMENT_PRECEDES_DETECTION",
            result["unresolved_information"],
        )

    def test_criteria_version_mismatch(self):
        self.assessment["criteria_version"] = "0.2"

        with self.assertRaises(ValueError):
            self.report()

    def test_event_transaction_mismatch(self):
        self.event["transaction_id"] = "TX-OTHER"

        with self.assertRaises(ValueError):
            self.report()

    def test_assessment_event_mismatch(self):
        self.assessment["event_id"] = "EVENT-OTHER"

        with self.assertRaises(ValueError):
            self.report()

    def test_unknown_condition_rejected(self):
        self.assessment["condition_states"][
            "UNKNOWN_CONDITION"
        ] = "CONFIRMED"

        with self.assertRaises(ValueError):
            self.report()

    def test_duplicate_evidence_identifier_rejected(self):
        self.transaction["records"].append(
            deepcopy(self.transaction["records"][0])
        )

        with self.assertRaises(ValueError):
            self.report()

    def test_missing_deadline_not_invented(self):
        del self.event["applicable_reporting_deadline"]

        result = self.report()

        self.assertEqual(
            result["reportability_status"], "REPORTABLE"
        )
        self.assertIsNone(
            result["applicable_reporting_deadline"]
        )
        self.assertEqual(
            result["deadline_status"], "UNDETERMINED"
        )
        self.assertIn(
            "REPORTING_DEADLINE_UNDETERMINED",
            result["unresolved_information"],
        )

    def test_supplied_deadline_not_independently_verified(self):
        result = self.report()

        self.assertEqual(
            result["deadline_status"], "SUPPLIED_NOT_VERIFIED"
        )

    def test_missing_responsible_authority(self):
        del self.criteria["responsible_authority"]

        result = self.report()

        self.assertTrue(result["escalation_required"])
        self.assertIn(
            "RESPONSIBLE_AUTHORITY_UNDEFINED",
            result["unresolved_information"],
        )

    def test_initial_report(self):
        result = self.report()

        self.assertEqual(result["report_version"], 1)
        self.assertEqual(result["report_stage"], "INITIAL")
        self.assertIsNone(result["previous_report_id"])
        self.assertEqual(result["previous_report_ids"], [])

    def test_follow_up_report(self):
        initial = self.report(assessment=None)

        follow_up = self.report(
            previous_reports=[initial]
        )

        self.assertEqual(follow_up["report_version"], 2)
        self.assertEqual(follow_up["report_stage"], "FOLLOW_UP")
        self.assertEqual(
            follow_up["previous_report_id"], initial["report_id"]
        )
        self.assertEqual(
            follow_up["event_id"], initial["event_id"]
        )
        self.assertEqual(
            follow_up["event_detected_at"],
            initial["event_detected_at"],
        )
        self.assertEqual(
            initial["reportability_status"], "UNDETERMINED"
        )
        self.assertEqual(
            follow_up["reportability_status"], "REPORTABLE"
        )

    def test_multiple_follow_up_reports(self):
        first = self.report(assessment=None)
        second = self.report(previous_reports=[first])

        third = self.report(
            previous_reports=[first, second]
        )

        self.assertEqual(third["report_version"], 3)
        self.assertEqual(
            third["previous_report_id"], second["report_id"]
        )
        self.assertEqual(
            third["previous_report_ids"],
            [first["report_id"], second["report_id"]],
        )

    def test_broken_report_history(self):
        first = self.report()
        second = self.report(previous_reports=[first])

        second["previous_report_id"] = "WRONG-REPORT-ID"

        with self.assertRaises(ValueError):
            self.report(previous_reports=[first, second])

    def test_changed_detection_timestamp_rejected(self):
        initial = self.report()

        self.event["detected_at"] = "2026-03-01T09:30:00Z"

        with self.assertRaises(ValueError):
            self.report(previous_reports=[initial])

    def test_periodic_reporting_linkage(self):
        initial = self.report()
        follow_up = self.report(previous_reports=[initial])

        self.assertTrue(initial["include_in_periodic_reporting"])
        self.assertTrue(follow_up["include_in_periodic_reporting"])
        self.assertEqual(
            initial["event_id"], follow_up["event_id"]
        )
        self.assertNotEqual(
            initial["report_id"], follow_up["report_id"]
        )

    def test_no_operational_authorization(self):
        result = self.report()

        for field in (
            "execution_authorized",
            "stop_authorized",
            "external_reporting_authorized",
            "operational_use_authorized",
            "independent_validation_completed",
            "configuration_approval_completed",
            "report_history_persisted",
            "escalation_performed",
        ):
            self.assertIs(result[field], False)

        self.assertEqual(result["review_status"], "PENDING")
        self.assertEqual(result["submission_status"], "NOT_SUBMITTED")
        self.assertEqual(result["event_status"], "OPEN")

    def test_inputs_not_modified(self):
        initial = self.report()
        history = [initial]

        original = deepcopy((
            self.transaction,
            self.event,
            self.criteria,
            self.assessment,
            history,
        ))

        self.report(previous_reports=history)

        self.assertEqual(
            (
                self.transaction,
                self.event,
                self.criteria,
                self.assessment,
                history,
            ),
            original,
        )


if __name__ == "__main__":
    unittest.main()
