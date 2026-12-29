import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from evaluate_requirements import (
    Evidence,
    EvidenceUnavailable,
    nda_evaluation,
)


class NDAEvaluationTests(unittest.TestCase):

    def setUp(self):
        self.context = {
            "project_id": "PRJ-001",
            "business_partner_id": "BP-001",
            "transaction_timestamp":
                "2026-03-01T10:00:00+09:00",
        }

        self.nda = {
            "nda_id": "NDA-001",
            "business_partner_id": "BP-001",
            "project_id": "PRJ-001",
            "agreement_status": "SIGNED",
            "signed_date": "2026-01-01",
            "effective_from": "2026-02-01",
            "effective_until": "2027-01-31",
            "registered_date": "2026-01-02",
            "verification_status": "VERIFIED",
        }

    def evaluate(
        self,
        requirement="effective_period",
        acquisition_status="RETRIEVED",
    ):
        facts = [
            {
                "acquisition_id": "ACQ-010",
                "fact_id": "FACT-010",
                "acquisition_status": "RETRIEVED",
                "acquired_value": [
                    {"folder_id": "FLD-002"}
                ],
            },
            {
                "acquisition_id": "ACQ-009",
                "fact_id": "FACT-009",
                "acquisition_status": "RETRIEVED",
                "acquired_value": [
                    {
                        "folder_id": "FLD-002",
                        "confidentiality_classification":
                            "CONFIDENTIAL",
                    }
                ],
            },
            {
                "acquisition_id": "ACQ-007",
                "fact_id": "FACT-007",
                "acquisition_status": acquisition_status,
                "acquired_value": (
                    [self.nda]
                    if acquisition_status == "RETRIEVED"
                    else []
                ),
            },
        ]

        return nda_evaluation(
            requirement,
            self.context,
            Evidence(facts),
            {},
            {},
        )

    def test_valid_nda(self):
        for requirement in (
            "conclusion",
            "effective_period",
            "project_coverage",
        ):
            with self.subTest(requirement=requirement):
                result = self.evaluate(requirement)
                self.assertEqual(
                    result["evaluation_state"], "WHITE"
                )

    def test_rejected_nda_without_dates(self):
        self.nda["agreement_status"] = "REJECTED"

        for field in (
            "signed_date",
            "effective_from",
            "effective_until",
        ):
            self.nda[field] = None

        for requirement in (
            "conclusion",
            "effective_period",
            "project_coverage",
        ):
            with self.subTest(requirement=requirement):
                result = self.evaluate(requirement)
                self.assertEqual(
                    result["evaluation_state"], "BLACK"
                )

    def test_expired_nda(self):
        self.nda["effective_until"] = "2026-02-28"

        result = self.evaluate()

        self.assertEqual(
            result["evaluation_state"], "BLACK"
        )

    def test_nda_not_yet_effective(self):
        self.nda["effective_from"] = "2026-04-01"

        result = self.evaluate()

        self.assertEqual(
            result["evaluation_state"], "BLACK"
        )

    def test_signed_nda_missing_date(self):
        self.nda["signed_date"] = None

        with self.assertRaises(EvidenceUnavailable):
            self.evaluate()

    def test_unverified_nda(self):
        self.nda["verification_status"] = "UNVERIFIED"

        result = self.evaluate()

        self.assertEqual(
            result["evaluation_state"], "GRAY"
        )

    def test_nda_record_not_found(self):
        result = self.evaluate(
            acquisition_status="NOT_FOUND"
        )

        self.assertEqual(
            result["evaluation_state"], "GRAY"
        )

    def test_unknown_agreement_status(self):
        self.nda["agreement_status"] = "UNKNOWN"

        result = self.evaluate()

        self.assertEqual(
            result["evaluation_state"], "GRAY"
        )

    def test_rejected_nda_wrong_project(self):
        self.nda["agreement_status"] = "REJECTED"
        self.nda["project_id"] = "PRJ-999"

        result = self.evaluate()

        self.assertEqual(
            result["evaluation_state"], "GRAY"
        )

    def test_rejected_nda_unverified(self):
        self.nda["agreement_status"] = "REJECTED"
        self.nda["verification_status"] = "UNVERIFIED"

        result = self.evaluate()

        self.assertEqual(
            result["evaluation_state"], "GRAY"
        )


if __name__ == "__main__":
    unittest.main()
