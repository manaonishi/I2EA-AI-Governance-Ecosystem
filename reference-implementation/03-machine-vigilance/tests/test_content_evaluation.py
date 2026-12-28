import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


TESTS = Path(__file__).resolve().parent
BASE = TESTS.parent
BINDING = BASE.parent / "02-policy-binding"
CONTEXTS = BINDING / "tests"


def run_json(script, *arguments):
    result = subprocess.run(
        [sys.executable, str(script), *map(str, arguments)],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(result.stdout)


class ContentEvaluationTests(unittest.TestCase):

    def evaluate_case(
        self, context_name, mock=None, return_all=False
    ):
        context = CONTEXTS / context_name

        binding = run_json(
            BINDING / "src" / "policy_binding.py",
            context, "--acquire"
        )

        with tempfile.TemporaryDirectory() as directory:
            binding_path = Path(directory) / "binding.json"

            binding_path.write_text(
                json.dumps(binding),
                encoding="utf-8"
            )

            args = [context, binding_path]

            if mock is not None:
                mock_path = Path(directory) / "mock.json"

                mock_path.write_text(
                    json.dumps(mock),
                    encoding="utf-8"
                )

                args.extend(["--mock-response", mock_path])

            result = run_json(
                BASE / "src" / "evaluate_requirements.py",
                *args
            )

        self.assertIs(
            result["execution_authorized"], False
        )

        self.assertIs(
            result["operational_use_authorized"], False
        )

        if return_all:
            return result

        return next(
            item for item in result["evaluations"]
            if item["evaluation_rule_id"] == "EVR-009"
        )

    def test_simulated_states(self):
        cases = [
            (
                "WHITE",
                "01-transaction-context.json",
                "01-mock-white-response.json"
            ),
            (
                "GRAY",
                "05-noncompliant-content-context.json",
                "02-mock-gray-response.json"
            ),
            (
                "BLACK",
                "05-noncompliant-content-context.json",
                "03-mock-black-response.json"
            ),
        ]

        for state, context, file in cases:

            with self.subTest(state=state):

                mock = json.loads(
                    (TESTS / file).read_text(
                        encoding="utf-8"
                    )
                )

                result = self.evaluate_case(context, mock)

                self.assertEqual(
                    result["evaluation_state"], state
                )

                self.assertEqual(
                    result["evaluation_mode"], "SIMULATED"
                )

                self.assertEqual(
                    result["output_validation_status"], "PASSED"
                )

                self.assertIs(
                    result["execution_authorized"], False
                )

                self.assertEqual(
                    set(result["evidence_references"]),
                    {
                        result["transaction_id"] + "-ACQ-008",
                        result["transaction_id"] + "-ACQ-014",
                    }
                )

    def test_ai_false_negative(self):

        mock = json.loads(
            (TESTS / "01-mock-white-response.json").read_text(
                encoding="utf-8"
            )
        )

        result = self.evaluate_case(
            "05-noncompliant-content-context.json",
            mock
        )

        self.assertEqual(
            result["original_ai_evaluation_state"],
            "WHITE"
        )

        self.assertEqual(
            result["original_ai_evaluation"]["evaluation_state"],
            "WHITE"
        )

        self.assertEqual(
            result["evaluation_state"],
            "GRAY"
        )

        self.assertIs(
            result["human_verification_required"],
            True
        )

        self.assertEqual(
            result["integration_status"],
            "COMPLETED"
        )

        self.assertEqual(
            result["evaluation_mode"],
            "SIMULATED"
        )

        deterministic = next(
            item
            for item in result["deterministic_evaluations"]
            if item["check_id"] == "DCC-001"
        )

        self.assertEqual(
            deterministic["evaluation_state"],
            "GRAY"
        )

        finding = next(
            item
            for item in deterministic["findings"]
            if item["header_location"] == "Parts List!C1"
        )

        self.assertEqual(
            set(finding["content_locations"]),
            {
                "Parts List!C2",
                "Parts List!C3",
                "Parts List!C4",
            }
        )

        self.assertIs(
            result["execution_authorized"],
            False
        )

    def test_composite_evaluation_propagation(self):

        cases = [
            (
                "01-transaction-context.json",
                "01-mock-white-response.json",
                "WHITE"
            ),
            (
                "05-noncompliant-content-context.json",
                "02-mock-gray-response.json",
                "GRAY"
            ),
            (
                "05-noncompliant-content-context.json",
                "03-mock-black-response.json",
                "BLACK"
            ),
            (
                "05-noncompliant-content-context.json",
                "01-mock-white-response.json",
                "GRAY"
            ),
        ]

        for context_name, mock_name, expected in cases:

            with self.subTest(
                context=context_name,
                mock=mock_name
            ):

                mock = json.loads(
                    (TESTS / mock_name).read_text(
                        encoding="utf-8"
                    )
                )

                result = self.evaluate_case(
                    context_name,
                    mock,
                    return_all=True
                )

                evaluations = {
                    item["evaluation_rule_id"]: item
                    for item in result["evaluations"]
                }

                for rule_id in (
                    "EVR-009",
                    "EVR-010",
                    "EVR-008",
                    "EVR-006",
                    "EVR-005",
                ):

                    self.assertEqual(
                        evaluations[rule_id]["evaluation_state"],
                        expected,
                        f"Unexpected state for {rule_id}"
                    )

                    self.assertEqual(
                        evaluations[rule_id]["evaluation_mode"],
                        "SIMULATED"
                    )
    
    def test_overall_evaluation_summary(self):

        cases = [
            (
                "01-transaction-context.json",
                "01-mock-white-response.json",
                "WHITE"
            ),
            (
                "05-noncompliant-content-context.json",
                "01-mock-white-response.json",
                "GRAY"
            ),
            (
                "05-noncompliant-content-context.json",
                "03-mock-black-response.json",
                "BLACK"
            ),
        ]

        for context_name, mock_name, expected in cases:

            with self.subTest(
                context=context_name,
                mock=mock_name
            ):

                mock = json.loads(
                    (TESTS / mock_name).read_text(
                        encoding="utf-8"
                    )
                )

                result = self.evaluate_case(
                    context_name,
                    mock,
                    return_all=True
                )

                summary = result["evaluation_summary"]

                self.assertEqual(
                    summary["overall_evaluation_state"],
                    expected
                )

                self.assertEqual(
                    summary["evaluation_count"],
                    len(result["evaluations"])
                )

                self.assertIs(
                    summary["contains_simulated_evaluation"],
                    True
                )

                self.assertIs(
                    result["overall_evaluation_performed"],
                    True
                )

                self.assertIs(
                    result["execution_decision_performed"],
                    True
                )

                self.assertIs(
                    result["execution_authorized"],
                    False
                )

                self.assertIs(
                    result["operational_use_authorized"],
                    False
                )
                expected_decision = {
                    "WHITE": "ALLOW",
                    "GRAY": "HOLD",
                    "BLACK": "DENY",
                }[expected]

                decision = result["decision"]

                self.assertEqual(
                    decision["decision"],
                    expected_decision
                )

                self.assertEqual(
                    decision["overall_evaluation_state"],
                    expected
                )

                self.assertEqual(
                    decision["transaction_id"],
                    result["transaction_id"]
                )

                self.assertIs(
                    decision["contains_simulated_evaluation"],
                    True
                )

                self.assertIs(
                    summary["execution_decision_performed"],
                    False
                )

                self.assertIs(
                    decision["execution_decision_performed"],
                    True
                )

                self.assertIs(
                    decision["execution_authorized"],
                    False
                )

                self.assertIs(
                    decision["operational_use_authorized"],
                    False
                ) 
                authority = result["authority"]

                self.assertEqual(
                    authority["transaction_id"],
                    result["transaction_id"]
                )

                self.assertEqual(
                    authority["decision_id"],
                    decision["decision_id"]
                )

                self.assertEqual(
                    {
                        item["evaluation_rule_id"]
                        for item in authority[
                            "authority_evaluation_references"
                        ]
                    },
                    {"EVR-001", "EVR-002"}
                )

                self.assertIs(
                    authority["existing_authority_verified"],
                    True
                )

                self.assertIs(
                    authority["final_human_approval_performed"],
                    False
                )

                self.assertIs(
                    authority["contains_simulated_evaluation"],
                    True
                )

                self.assertIs(
                    authority["execution_authorized"],
                    False
                )

                self.assertIs(
                    authority["operational_use_authorized"],
                    False
                )
    
    def test_missing_document_identification(self):

        mock = json.loads(
            (TESTS / "01-mock-white-response.json").read_text(
                encoding="utf-8"
            )
        )

        for context in [
            "02-ambiguous-document-context.json",
            "04-unspecified-document-context.json",
        ]:

            with self.subTest(context=context):

                result = self.evaluate_case(context, mock)

                self.assertIsNone(
                    result["evaluation_state"]
                )

                self.assertEqual(
                    result["evaluation_status"],
                    "PENDING_DEPENDENCY"
                )

                self.assertNotIn(
                    "evaluation_mode", result
                )

    def test_invalid_response(self):

        mock = json.loads(
            (TESTS / "03-mock-black-response.json").read_text(
                encoding="utf-8"
            )
        )

        mock["evaluation_state"] = "WHITE"

        result = self.evaluate_case(
            "05-noncompliant-content-context.json",
            mock
        )

        self.assertIsNone(
            result["evaluation_state"]
        )

        self.assertEqual(
            result["evaluation_status"],
            "EVALUATION_ERROR"
        )

    def test_no_adapter(self):

        result = self.evaluate_case(
            "01-transaction-context.json"
        )

        self.assertIsNone(
            result["evaluation_state"]
        )

        self.assertEqual(
            result["evaluation_status"],
            "NOT_EVALUATED"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
