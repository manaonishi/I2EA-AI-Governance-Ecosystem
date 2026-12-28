"""Tests for D-3 development feedback."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "src"))

from development_feedback import (
    build_development_feedback,
    FEEDBACK_TARGETS,
)


class DevelopmentFeedbackTests(unittest.TestCase):

    def setUp(self):
        self.periodic = {
            "report_id": "D4-TEST-001",
            "report_type": "PERIODIC_REPORT",
            "operational_use_authorized": False,
            "period": {
                "start": "2026-03-01T00:00:00Z",
                "end": "2026-04-01T00:00:00Z",
            },
            "evaluation_summary": {
                "state_counts": {
                    "WHITE": 20,
                    "GRAY": 3,
                    "BLACK": 5,
                },
                "status_counts": {
                    "COMPLETED": 25,
                    "PENDING_EVIDENCE": 3,
                    "EVALUATION_ERROR": 2,
                },
            },
            "execution_summary": {
                "disposition_counts": {
                    "ALLOW": 10,
                    "HOLD": 3,
                    "DENY": 5,
                    "STOP": 2,
                },
            },
            "evidence_summary": {
                "open_gap_type_counts": {
                    "MISSING_REQUIRED_RECORD": 2,
                    "UNRESOLVED_REFERENCE": 1,
                },
            },
            "findings": [],
        }

        self.thresholds = {
            "black_evaluation_count": 5,
            "gray_evaluation_count": 3,
            "evaluation_error_count": 2,
            "stop_disposition_count": 2,
            "open_gap_count": 3,
        }

        self.event = {
            "report_id": "D5-TEST-001",
            "report_type": "EXPEDITED_REPORT",
            "report_version": 1,
            "event_id": "EVENT-001",
            "transaction_id": "TX-001",
            "reportability_status": "REPORTABLE",
            "unresolved_information": [],
            "operational_use_authorized": False,
        }

    def feedback(self, **kwargs):
        arguments = {
            "periodic_report": self.periodic,
            "expedited_reports": [],
            "thresholds": self.thresholds,
        }
        arguments.update(kwargs)

        return build_development_feedback(**arguments)

    def candidate(self, result, trigger):
        return next(
            item for item in result["feedback_candidates"]
            if item["trigger"] == trigger
        )

    def test_black_review_includes_policy(self):
        result = self.feedback()
        candidate = self.candidate(
            result, "BLACK_EVALUATION_COUNT"
        )

        self.assertIn(
            "POLICY", candidate["candidate_review_targets"]
        )
        self.assertIn(
            "AI_MODEL", candidate["candidate_review_targets"]
        )
        self.assertIn(
            "USER_TRAINING", candidate["candidate_review_targets"]
        )
        self.assertEqual(candidate["observed_count"], 5)

    def test_black_does_not_establish_model_failure(self):
        result = self.feedback()
        candidate = self.candidate(
            result, "BLACK_EVALUATION_COUNT"
        )

        self.assertEqual(
            candidate["cause_assessment_status"], "NOT_ASSESSED"
        )
        self.assertIsNone(candidate["confirmed_cause"])
        self.assertIsNone(candidate["recommended_change"])

    def test_gray_review(self):
        result = self.feedback()
        candidate = self.candidate(
            result, "GRAY_EVALUATION_COUNT"
        )

        self.assertIn(
            "EVIDENCE_MANAGEMENT",
            candidate["candidate_review_targets"],
        )
        self.assertIn(
            "EVALUATION_METHOD",
            candidate["candidate_review_targets"],
        )
        self.assertEqual(candidate["observed_count"], 3)

    def test_evaluation_error_review(self):
        result = self.feedback()
        candidate = self.candidate(
            result, "EVALUATION_ERROR_COUNT"
        )

        self.assertEqual(candidate["observed_count"], 2)
        self.assertIn(
            "EVALUATION_METHOD",
            candidate["candidate_review_targets"],
        )

    def test_stop_review_does_not_establish_control_failure(self):
        result = self.feedback()
        candidate = self.candidate(
            result, "STOP_DISPOSITION_COUNT"
        )

        self.assertIn(
            "EXECUTION_CONTROL",
            candidate["candidate_review_targets"],
        )
        self.assertIsNone(candidate["confirmed_cause"])
        self.assertEqual(
            candidate["cause_assessment_status"], "NOT_ASSESSED"
        )

    def test_evidence_gap_review(self):
        result = self.feedback()
        candidate = self.candidate(
            result, "OPEN_GAP_COUNT"
        )

        self.assertEqual(candidate["observed_count"], 3)
        self.assertIn(
            "EVIDENCE_MANAGEMENT",
            candidate["candidate_review_targets"],
        )

    def test_threshold_boundary_inclusive(self):
        result = self.feedback()

        self.assertEqual(result["candidate_count"], 5)

    def test_below_threshold_no_candidate(self):
        thresholds = {
            key: value + 1
            for key, value in self.thresholds.items()
        }

        result = self.feedback(thresholds=thresholds)

        self.assertEqual(result["candidate_count"], 0)

    def test_missing_threshold_not_invented(self):
        result = self.feedback(thresholds={})

        self.assertEqual(result["candidate_count"], 0)
        self.assertEqual(
            result["review_trigger_thresholds"], {}
        )
        self.assertEqual(len(result["findings"]), 5)

        for finding in result["findings"]:
            self.assertEqual(
                finding["code"],
                "REVIEW_THRESHOLD_NOT_CONFIGURED",
            )

    def test_invalid_thresholds_rejected(self):
        for value in (0, -1, True, 1.5, "5"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.feedback(thresholds={
                        "black_evaluation_count": value,
                    })

    def test_unknown_threshold_rejected(self):
        with self.assertRaises(ValueError):
            self.feedback(thresholds={
                "unsupported_metric": 5,
            })

    def test_invalid_reporting_count_rejected(self):
        for value in (-1, True, 1.5, "5"):
            with self.subTest(value=value):
                self.periodic["evaluation_summary"][
                    "state_counts"
                ]["BLACK"] = value

                with self.assertRaises(ValueError):
                    self.feedback()

    def test_periodic_findings_generate_review(self):
        self.periodic["findings"] = [{
            "code": "INDEPENDENT_INTAKE_COVERAGE_NOT_AVAILABLE",
        }]

        result = self.feedback()
        candidate = self.candidate(
            result, "PERIODIC_REPORT_FINDINGS"
        )

        self.assertIn(
            "EVIDENCE_MANAGEMENT",
            candidate["candidate_review_targets"],
        )
        self.assertEqual(
            candidate["source_report_ids"],
            [self.periodic["report_id"]],
        )

    def test_reportable_event_generates_review(self):
        result = self.feedback(
            expedited_reports=[self.event]
        )
        candidate = self.candidate(
            result, "REPORTABLE_EVENT"
        )

        self.assertEqual(candidate["event_id"], "EVENT-001")
        self.assertEqual(
            set(candidate["candidate_review_targets"]),
            FEEDBACK_TARGETS,
        )
        self.assertIsNone(candidate["confirmed_cause"])

    def test_undetermined_event_generates_review(self):
        self.event["reportability_status"] = "UNDETERMINED"

        result = self.feedback(
            expedited_reports=[self.event]
        )
        candidate = self.candidate(
            result, "UNDETERMINED_EVENT"
        )

        self.assertIn(
            "EVIDENCE_MANAGEMENT",
            candidate["candidate_review_targets"],
        )

    def test_not_reportable_event_without_unresolved_information(self):
        self.event["reportability_status"] = "NOT_REPORTABLE"

        result = self.feedback(
            expedited_reports=[self.event]
        )

        self.assertFalse(any(
            item["event_id"] == "EVENT-001"
            for item in result["feedback_candidates"]
        ))

    def test_not_reportable_event_with_unresolved_information(self):
        self.event["reportability_status"] = "NOT_REPORTABLE"
        self.event["unresolved_information"] = [
            "ADDITIONAL_INFORMATION_REQUIRED",
        ]

        result = self.feedback(
            expedited_reports=[self.event]
        )
        candidate = self.candidate(
            result, "UNRESOLVED_EVENT_INFORMATION"
        )

        self.assertEqual(candidate["event_id"], "EVENT-001")

    def test_follow_up_event_not_double_counted(self):
        initial = deepcopy(self.event)
        initial["reportability_status"] = "UNDETERMINED"

        follow_up = deepcopy(self.event)
        follow_up["report_id"] = "D5-TEST-002"
        follow_up["report_version"] = 2

        result = self.feedback(
            expedited_reports=[follow_up, initial]
        )

        event_candidates = [
            item for item in result["feedback_candidates"]
            if item["event_id"] == "EVENT-001"
        ]

        self.assertEqual(len(event_candidates), 1)
        self.assertEqual(
            event_candidates[0]["trigger"], "REPORTABLE_EVENT"
        )
        self.assertEqual(
            event_candidates[0]["source_report_ids"],
            ["D5-TEST-001", "D5-TEST-002"],
        )
        self.assertEqual(
            result["observed_metrics"][
                "supplied_expedited_event_count"
            ],
            1,
        )

    def test_duplicate_report_identifier_rejected(self):
        with self.assertRaises(ValueError):
            self.feedback(expedited_reports=[
                self.event, deepcopy(self.event),
            ])

    def test_duplicate_event_version_rejected(self):
        duplicate = deepcopy(self.event)
        duplicate["report_id"] = "D5-TEST-002"

        with self.assertRaises(ValueError):
            self.feedback(expedited_reports=[
                self.event, duplicate,
            ])

    def test_event_transaction_mismatch_rejected(self):
        follow_up = deepcopy(self.event)
        follow_up["report_id"] = "D5-TEST-002"
        follow_up["report_version"] = 2
        follow_up["transaction_id"] = "TX-OTHER"

        with self.assertRaises(ValueError):
            self.feedback(expedited_reports=[
                self.event, follow_up,
            ])

    def test_source_report_references_preserved(self):
        result = self.feedback(
            expedited_reports=[self.event]
        )

        self.assertEqual(
            result["source_report_ids"],
            ["D4-TEST-001", "D5-TEST-001"],
        )
        self.assertEqual(
            result["source_period"],
            self.periodic["period"],
        )

    def test_no_automatic_modification(self):
        result = self.feedback(
            expedited_reports=[self.event]
        )

        for field in (
            "automatic_policy_modification",
            "automatic_threshold_modification",
            "automatic_model_modification",
            "change_approved",
            "change_implemented",
            "cause_assessment_completed",
            "feedback_history_persisted",
            "independent_validation_completed",
            "execution_authorized",
            "external_reporting_authorized",
            "operational_use_authorized",
        ):
            self.assertIs(result[field], False)

        for candidate in result["feedback_candidates"]:
            self.assertFalse(candidate["change_approved"])
            self.assertFalse(candidate["change_implemented"])
            self.assertTrue(candidate["human_review_required"])
            self.assertEqual(candidate["review_status"], "PENDING")

    def test_candidate_identifiers_unique(self):
        result = self.feedback(
            expedited_reports=[self.event]
        )

        identifiers = {
            item["feedback_candidate_id"]
            for item in result["feedback_candidates"]
        }

        self.assertEqual(
            len(identifiers), result["candidate_count"]
        )

    def test_non_reference_report_rejected(self):
        self.periodic["operational_use_authorized"] = True

        with self.assertRaises(ValueError):
            self.feedback()

    def test_inputs_not_modified(self):
        reports = [self.event]

        original = deepcopy((
            self.periodic,
            reports,
            self.thresholds,
        ))

        self.feedback(expedited_reports=reports)

        self.assertEqual(
            (
                self.periodic,
                reports,
                self.thresholds,
            ),
            original,
        )


if __name__ == "__main__":
    unittest.main()
