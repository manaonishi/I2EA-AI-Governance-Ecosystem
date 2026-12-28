"""Integration tests for DSE, AIDOA and reporting feedback."""

import sys
import unittest
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent

sys.path.insert(0, str(BASE / "src"))
sys.path.insert(0, str(ROOT / "05-data-model" / "tests"))

import test_dse_assessment as dse_fixture

from dse_aidoa_mapping import map_dse_transaction
from periodic_reporting import build_periodic_report
from expedited_reporting import build_expedited_report
from development_feedback import build_development_feedback


class ReportingIntegrationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        dse_fixture.DSEAssessmentTests.setUpClass()
        cls.transactions = (
            dse_fixture.DSEAssessmentTests.transactions
        )

    def transaction(self, name):
        return deepcopy(self.transactions[name])

    def reporting_period(self, transaction):
        timestamps = [
            transaction["created_at"],
            transaction["updated_at"],
        ]

        timestamps.extend(
            record["recorded_at"]
            for record in transaction["records"]
        )

        dates = [
            datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
            for value in timestamps
        ]

        start = min(dates) - timedelta(seconds=1)
        end = max(dates) + timedelta(seconds=1)

        return start.isoformat(), end.isoformat()

    def periodic_report(self, transaction, mapping):
        start, end = self.reporting_period(transaction)

        return build_periodic_report(
            [transaction],
            [mapping],
            start,
            end,
        )

    def expedited_report(self, transaction):
        transaction_id = transaction["transaction_id"]

        evidence_ids = [
            record["record_id"]
            for record in transaction["records"]
            if record["evidence_category"] == "EXECUTION"
        ]

        detected = datetime.fromisoformat(
            transaction["updated_at"].replace("Z", "+00:00")
        ) + timedelta(seconds=1)

        event = {
            "event_id": "INTEGRATION-EVENT-001",
            "transaction_id": transaction_id,
            "source": "HUMAN_VIGILANCE",
            "detected_at": detected.isoformat(),
            "description": (
                "Synthetic significant-event candidate "
                "linked to Project Sakura execution evidence."
            ),
            "evidence_record_references": evidence_ids,
        }

        criteria = {
            "criteria_id": "INTEGRATION-CRITERIA-001",
            "criteria_version": "0.1",
            "required_conditions": [
                "SIGNIFICANT_EVENT_CONFIRMED",
            ],
            "responsible_authority":
                "TEST-REPORTING-AUTHORITY",
            "escalation_authority":
                "TEST-REVIEW-AUTHORITY",
            "operational_use_authorized": False,
        }

        assessment = {
            "assessment_id": "INTEGRATION-ASSESSMENT-001",
            "event_id": event["event_id"],
            "transaction_id": transaction_id,
            "criteria_id": criteria["criteria_id"],
            "criteria_version": criteria["criteria_version"],
            "assessment_source": "SYNTHETIC_TEST",
            "assessed_at": (
                detected + timedelta(seconds=1)
            ).isoformat(),
            "rationale": (
                "Synthetic confirmation for integration testing. "
                "No actual reporting obligation is established."
            ),
            "criteria_applicability": "APPLICABLE",
            "condition_states": {
                "SIGNIFICANT_EVENT_CONFIRMED": "CONFIRMED",
            },
            "evidence_record_references": evidence_ids,
        }

        return build_expedited_report(
            transaction,
            event,
            criteria,
            assessment,
        )

    def assert_no_authorization(self, *results):
        for result in results:
            for field in (
                "execution_authorized",
                "external_reporting_authorized",
                "operational_use_authorized",
            ):
                self.assertIs(result[field], False)

    def test_dse_to_mapping_to_periodic_reporting(self):
        cases = {
            "completed": "ALLOW",
            "held": "HOLD",
            "denied": "DENY",
            "safe_stop": "STOP",
            "unconfirmed_stop": "STOP",
        }

        for name, disposition in cases.items():
            with self.subTest(case=name):
                transaction = self.transaction(name)

                mapping = map_dse_transaction(transaction)

                report = self.periodic_report(
                    transaction, mapping
                )

                self.assertEqual(
                    report["transaction_summary"][
                        "supplied_transaction_count"
                    ],
                    1,
                )

                self.assertEqual(
                    report["execution_summary"][
                        "disposition_counts"
                    ].get(disposition),
                    1,
                )

                self.assertEqual(
                    report["aidoa_summary"][
                        "mapping_record_count"
                    ],
                    len(mapping["mappings"]),
                )

                self.assert_no_authorization(mapping, report)

    def test_periodic_reporting_to_feedback(self):
        transaction = self.transaction("denied")

        mapping = map_dse_transaction(transaction)

        report = self.periodic_report(
            transaction, mapping
        )

        feedback = build_development_feedback(
            report,
            thresholds={
                "black_evaluation_count": 1,
            },
        )

        candidates = [
            candidate
            for candidate in feedback["feedback_candidates"]
            if candidate["trigger"] == "BLACK_EVALUATION_COUNT"
        ]

        self.assertEqual(len(candidates), 1)

        self.assertIn(
            "POLICY",
            candidates[0]["candidate_review_targets"],
        )

        self.assertEqual(
            candidates[0]["source_report_ids"],
            [report["report_id"]],
        )

        self.assertIsNone(
            candidates[0]["confirmed_cause"]
        )

        self.assert_no_authorization(
            mapping, report, feedback
        )

    def test_dse_to_expedited_reporting(self):
        transaction = self.transaction("unconfirmed_stop")

        report = self.expedited_report(transaction)

        self.assertEqual(
            report["transaction_id"],
            transaction["transaction_id"],
        )

        self.assertEqual(
            report["reportability_status"],
            "REPORTABLE",
        )

        record_ids = {
            record["record_id"]
            for record in transaction["records"]
        }

        self.assertTrue(
            set(report["evidence_record_references"])
            .issubset(record_ids)
        )

        self.assertTrue(report["human_review_required"])

        self.assertEqual(
            report["submission_status"],
            "NOT_SUBMITTED",
        )

        self.assert_no_authorization(report)

    def test_periodic_and_expedited_reports_to_feedback(self):
        transaction = self.transaction("unconfirmed_stop")

        mapping = map_dse_transaction(transaction)

        periodic = self.periodic_report(
            transaction, mapping
        )

        expedited = self.expedited_report(transaction)

        feedback = build_development_feedback(
            periodic,
            expedited_reports=[expedited],
            thresholds={
                "stop_disposition_count": 1,
            },
        )

        triggers = {
            candidate["trigger"]
            for candidate in feedback["feedback_candidates"]
        }

        self.assertIn(
            "STOP_DISPOSITION_COUNT", triggers
        )

        self.assertIn(
            "REPORTABLE_EVENT", triggers
        )

        self.assertEqual(
            set(feedback["source_report_ids"]),
            {
                periodic["report_id"],
                expedited["report_id"],
            },
        )

        self.assertFalse(feedback["change_approved"])
        self.assertFalse(feedback["change_implemented"])

        self.assert_no_authorization(
            mapping, periodic, expedited, feedback
        )

    def test_stop_and_safe_state_remain_distinct(self):
        cases = {
            "safe_stop": "SAFE_STATE",
            "unconfirmed_stop": "STOP_UNCONFIRMED",
        }

        for name, expected_status in cases.items():
            with self.subTest(case=name):
                transaction = self.transaction(name)

                mapping = map_dse_transaction(transaction)

                report = self.periodic_report(
                    transaction, mapping
                )

                self.assertEqual(
                    report["execution_summary"][
                        "disposition_counts"
                    ].get("STOP"),
                    1,
                )

                self.assertEqual(
                    report["execution_summary"][
                        "status_counts"
                    ].get(expected_status),
                    1,
                )

    def test_no_automatic_reporting_from_black(self):
        transaction = self.transaction("denied")

        mapping = map_dse_transaction(transaction)

        report = self.periodic_report(
            transaction, mapping
        )

        feedback = build_development_feedback(
            report,
            thresholds={
                "black_evaluation_count": 1,
            },
        )

        self.assertEqual(
            feedback["observed_metrics"][
                "supplied_expedited_event_count"
            ],
            0,
        )

        self.assertFalse(any(
            candidate["trigger"] == "REPORTABLE_EVENT"
            for candidate in feedback["feedback_candidates"]
        ))

        self.assert_no_authorization(
            mapping, report, feedback
        )

    def test_expedited_reporting_to_periodic_reporting(self):
        transaction = self.transaction("unconfirmed_stop")

        mapping = map_dse_transaction(transaction)
        expedited = self.expedited_report(transaction)

        start, end = self.reporting_period(transaction)

        report_dates = [
            datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
            for value in (
                end,
                expedited["generated_at"],
                expedited["event_detected_at"],
            )
        ]

        end = (
            max(report_dates) + timedelta(seconds=1)
        ).isoformat()

        periodic = build_periodic_report(
            [transaction],
            [mapping],
            start,
            end,
            expedited_reports=[expedited],
        )

        summary = periodic["expedited_reporting_summary"]

        self.assertEqual(summary["input_status"], "SUPPLIED")
        self.assertEqual(summary["supplied_report_count"], 1)
        self.assertEqual(summary["unique_event_count"], 1)

        self.assertEqual(
            summary["reportability_status_counts"],
            {"REPORTABLE": 1},
        )

        event = summary["events"][0]

        self.assertEqual(
            event["event_id"],
            expedited["event_id"],
        )

        self.assertEqual(
            event["latest_report_id"],
            expedited["report_id"],
        )

        self.assertEqual(
            event["transaction_id"],
            transaction["transaction_id"],
        )

        self.assertFalse(
            summary["independent_report_coverage_verified"]
        )

        feedback = build_development_feedback(
            periodic,
            expedited_reports=[expedited],
            thresholds={
                "stop_disposition_count": 1,
            },
        )

        event_candidates = [
            candidate
            for candidate in feedback["feedback_candidates"]
            if candidate["trigger"] == "REPORTABLE_EVENT"
        ]

        self.assertEqual(len(event_candidates), 1)

        self.assertEqual(
            event_candidates[0]["event_id"],
            expedited["event_id"],
        )

        self.assert_no_authorization(
            mapping, expedited, periodic, feedback
        )
    
    def test_source_evidence_not_modified(self):
        transaction = self.transaction("unconfirmed_stop")
        original = deepcopy(transaction)

        mapping = map_dse_transaction(transaction)

        periodic = self.periodic_report(
            transaction, mapping
        )

        expedited = self.expedited_report(transaction)

        original_reports = deepcopy(
            (periodic, expedited)
        )

        build_development_feedback(
            periodic,
            expedited_reports=[expedited],
        )

        self.assertEqual(transaction, original)

        self.assertEqual(
            (periodic, expedited),
            original_reports,
        )


if __name__ == "__main__":
    unittest.main()
