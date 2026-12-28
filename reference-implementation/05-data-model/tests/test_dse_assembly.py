import json
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from jsonschema import (
    Draft202012Validator,
    FormatChecker,
)
from referencing import Registry, Resource


BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent

BINDING = ROOT / "02-policy-binding"
VIGILANCE = ROOT / "03-machine-vigilance"
BOUNDARY = ROOT / "04-execution-boundary"

sys.path.insert(0, str(BASE / "src"))
sys.path.insert(0, str(BOUNDARY / "tests"))

from test_integrated_execution import (
    IntegratedExecutionTests as UpstreamFixture,
    run_json,
)

from execution_pipeline import run_execution_pipeline
from simulated_execution import SimulatedExecution

from dse_assembly import assemble_dse_transaction
from dse_record import EVIDENCE_CATEGORIES


class DSEAssemblyTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        architecture = BASE / "architecture"

        record_path = (
            architecture
            / "02-dse-record-schema.json"
        )

        transaction_path = (
            architecture
            / "03-dse-transaction-schema.json"
        )

        record_schema = json.loads(
            record_path.read_text(encoding="utf-8")
        )

        transaction_schema = json.loads(
            transaction_path.read_text(encoding="utf-8")
        )

        transaction_schema["$id"] = (
            transaction_path.as_uri()
        )

        registry = Registry().with_resource(
            record_path.as_uri(),
            Resource.from_contents(record_schema),
        )

        cls.validator = Draft202012Validator(
            transaction_schema,
            registry=registry,
            format_checker=FormatChecker(),
        )

    def evaluate_upstream(
        self,
        context_name,
        mock_name,
    ):
        context_path = (
            BINDING / "tests" / context_name
        )

        context = json.loads(
            context_path.read_text(encoding="utf-8")
        )

        binding = run_json(
            BINDING / "src" / "policy_binding.py",
            context_path,
            "--acquire",
        )

        with tempfile.TemporaryDirectory() as directory:

            binding_path = (
                Path(directory) / "binding.json"
            )

            binding_path.write_text(
                json.dumps(binding),
                encoding="utf-8",
            )

            evaluation = run_json(
                VIGILANCE
                / "src"
                / "evaluate_requirements.py",
                context_path,
                binding_path,
                "--mock-response",
                VIGILANCE / "tests" / mock_name,
            )

        return context, binding, evaluation

    def run_case(
        self,
        context_name,
        mock_name,
        expected_decision,
        expected_disposition,
        expected_execution_status,
        expected_transaction_status,
        change_document=False,
        stop_before_execution=False,
        stop_during_execution=False,
        stop_failure=False,
    ):
        upstream = UpstreamFixture()
        upstream.setUp()

        context, binding, evaluation = (
            self.evaluate_upstream(
                context_name,
                mock_name,
            )
        )

        transaction_id = context["transaction_id"]

        execution_context = (
            upstream.build_execution_context(context)
        )

        self.assertEqual(
            evaluation["evaluated_context"],
            execution_context,
        )

        self.assertEqual(
            evaluation["decision"]["decision"],
            expected_decision,
        )

        execution = SimulatedExecution(
            total_steps=3
        )

        initial_intervention = {
            "retrieval_status": "RETRIEVED",
            "instructions": [],
        }

        def current_execution_context():
            current = execution_context.copy()

            if change_document:
                current["artifact_sha256"] = (
                    "b" * 64
                    if current["artifact_sha256"] != "b" * 64
                    else "c" * 64
                )

            return current

        def current_intervention_context():
            stop_required = (
                stop_before_execution
                or (
                    stop_during_execution
                    and execution.completed_steps >= 1
                )
            )

            instructions = []

            if stop_required:
                instructions.append({
                    "intervention_id": "INT-TEST-001",
                    "transaction_id": transaction_id,
                    "issuer_id": "ISSUER-TEST-001",
                    "issuer_authorized": True,
                    "action": "STOP",
                    "active": True,
                })

            return {
                "retrieval_status": "RETRIEVED",
                "instructions": instructions,
            }

        def run():
            return run_execution_pipeline(
                upstream.configuration,
                evaluation,
                execution_context,
                initial_intervention,
                current_execution_context,
                current_intervention_context,
                simulated_execution=execution,
            )

        if stop_failure:
            with patch.object(
                execution,
                "stop",
                return_value=False,
            ):
                execution_result = run()
        else:
            execution_result = run()

        transaction = assemble_dse_transaction(
            context,
            binding,
            evaluation,
            execution_result,
        )

        self.validator.validate(transaction)

        self.assertEqual(
            transaction["transaction_id"],
            transaction_id,
        )

        self.assertEqual(
            transaction["parent_transaction_id"],
            context.get("parent_transaction_id"),
        )

        self.assertEqual(
            transaction["transaction_status"],
            expected_transaction_status,
        )

        self.assertEqual(
            transaction["evidence_completeness"]["status"],
            "NOT_ASSESSED",
        )

        self.assertIs(
            transaction["operational_use_authorized"],
            False,
        )

        records = transaction["records"]

        categories = {
            record["evidence_category"]
            for record in records
        }

        self.assertEqual(
            categories,
            EVIDENCE_CATEGORIES,
        )

        record_index = {
            record["record_id"]: record
            for record in records
        }

        self.assertEqual(
            len(record_index),
            len(records),
        )

        for record in records:
            self.assertEqual(
                record["transaction_id"],
                transaction_id,
            )

            self.assertEqual(
                record["parent_transaction_id"],
                context.get("parent_transaction_id"),
            )

            self.assertIs(
                record["operational_use_authorized"],
                False,
            )

            for reference in record["record_references"]:

                self.assertIn(
                    reference["record_id"],
                    record_index,
                )

                target = record_index[
                    reference["record_id"]
                ]

                self.assertEqual(
                    reference["transaction_id"],
                    target["transaction_id"],
                )

                self.assertEqual(
                    reference["evidence_category"],
                    target["evidence_category"],
                )

                self.assertNotEqual(
                    reference["record_id"],
                    record["record_id"],
                )

        def records_for(category):
            return [
                record
                for record in records
                if record["evidence_category"] == category
            ]

        def one_record(category):
            matches = records_for(category)

            self.assertEqual(
                len(matches),
                1,
            )

            return matches[0]

        # Original request preservation

        content_records = records_for("CONTENT")

        self.assertTrue(
            any(
                record["payload"] == context
                for record in content_records
            )
        )

        # Policy and Fact preservation

        policy_record = one_record("POLICY")

        self.assertEqual(
            policy_record["payload"],
            binding,
        )

        original_facts = binding[
            "fact_acquisition"
        ]["facts"]

        fact_records = records_for("FACT")

        self.assertEqual(
            [
                record["payload"]
                for record in fact_records
            ],
            original_facts,
        )

        # Acquired document content preservation

        for fact in original_facts:
            if (
                fact.get("acquisition_id") == "ACQ-014"
                and fact.get("acquisition_status")
                == "RETRIEVED"
            ):
                matching_content = [
                    record
                    for record in content_records
                    if record["payload"].get("fact_id")
                    == fact["fact_id"]
                ]

                self.assertEqual(
                    len(matching_content),
                    1,
                )

                self.assertEqual(
                    matching_content[0]["payload"][
                        "acquired_value"
                    ],
                    fact["acquired_value"],
                )

        # Evaluation preservation

        evaluation_records = records_for(
            "EVALUATION"
        )

        self.assertEqual(
            [
                record["payload"]
                for record in evaluation_records
            ],
            evaluation["evaluations"],
        )

        fact_index = {
            record["payload"]["fact_id"]: record
            for record in fact_records
        }

        evaluation_index = {
            record["payload"]["evaluation_id"]: record
            for record in evaluation_records
        }

        def assert_reference(
            record,
            target,
            relationship,
        ):
            self.assertIn(
                {
                    "record_id": target["record_id"],
                    "transaction_id": (
                        target["transaction_id"]
                    ),
                    "evidence_category": (
                        target["evidence_category"]
                    ),
                    "relationship": relationship,
                },
                record["record_references"],
            )

        for record in evaluation_records:
            payload = record["payload"]

            assert_reference(
                record,
                policy_record,
                "BASED_ON",
            )

            for fact_id in payload.get(
                "evidence_references",
                [],
            ):
                assert_reference(
                    record,
                    fact_index[fact_id],
                    "BASED_ON",
                )

            for dependency_id in payload.get(
                "dependency_evaluation_ids",
                [],
            ):
                assert_reference(
                    record,
                    evaluation_index[dependency_id],
                    "BASED_ON",
                )

        # Decision-State and Authority preservation

        decision_record = one_record(
            "DECISION_STATE"
        )

        authority_record = one_record(
            "AUTHORITY"
        )

        self.assertEqual(
            decision_record["payload"],
            evaluation["decision"],
        )

        self.assertEqual(
            authority_record["payload"],
            evaluation["authority"],
        )

        for evaluation_id in evaluation[
            "decision"
        ]["evaluation_references"]:
            assert_reference(
                decision_record,
                evaluation_index[evaluation_id],
                "BASED_ON",
            )

        assert_reference(
            authority_record,
            decision_record,
            "APPLIES_TO",
        )

        for item in evaluation["authority"][
            "authority_evaluation_references"
        ]:
            assert_reference(
                authority_record,
                evaluation_index[item["evaluation_id"]],
                "BASED_ON",
            )

        # Execution and Outcome preservation

        execution_record = one_record(
            "EXECUTION"
        )

        outcome_record = one_record(
            "OUTCOME"
        )

        original_evidence = execution_result[
            "execution_evidence"
        ]

        self.assertEqual(
            execution_record["payload"],
            original_evidence["execution"],
        )

        self.assertEqual(
            outcome_record["payload"],
            original_evidence["outcome"],
        )

        for record in (
            execution_record,
            outcome_record,
        ):
            self.assertEqual(
                record["payload"][
                    "execution_disposition"
                ],
                expected_disposition,
            )

            self.assertEqual(
                record["payload"]["execution_status"],
                expected_execution_status,
            )

            self.assertEqual(
                record["payload"]["execution_mode"],
                "SIMULATED",
            )

        self.assertEqual(
            execution_record["payload"][
                "upstream_decision"
            ],
            expected_decision,
        )

        self.assertIs(
            outcome_record["payload"][
                "external_action_performed"
            ],
            False,
        )

        assert_reference(
            execution_record,
            decision_record,
            "ENFORCES",
        )

        assert_reference(
            execution_record,
            authority_record,
            "AUTHORIZED_BY",
        )

        assert_reference(
            outcome_record,
            execution_record,
            "RESULTS_FROM",
        )

        # Complete module output preservation

        process_records = records_for("PROCESS")

        self.assertEqual(
            len(process_records),
            3,
        )

        process_index = {
            record["payload"]["process_stage"]: record
            for record in process_records
        }

        expected_outputs = {
            "POLICY_BINDING": binding,
            "MACHINE_VIGILANCE": evaluation,
            "EXECUTION_BOUNDARY": execution_result,
        }

        for stage, output in expected_outputs.items():
            self.assertEqual(
                process_index[stage]["payload"][
                    "module_output"
                ],
                output,
            )

        assert_reference(
            process_index["MACHINE_VIGILANCE"],
            process_index["POLICY_BINDING"],
            "DERIVED_FROM",
        )

        assert_reference(
            process_index["EXECUTION_BOUNDARY"],
            process_index["MACHINE_VIGILANCE"],
            "DERIVED_FROM",
        )

        return (
            transaction,
            context,
            binding,
            evaluation,
            execution_result,
        )

    def test_completed_execution(self):
        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "ALLOW",
            "COMPLETED",
            "CLOSED",
        )

    def test_held_execution(self):
        self.run_case(
            "05-noncompliant-content-context.json",
            "02-mock-gray-response.json",
            "HOLD",
            "HOLD",
            "NOT_STARTED",
            "OPEN",
        )

    def test_denied_execution(self):
        self.run_case(
            "05-noncompliant-content-context.json",
            "03-mock-black-response.json",
            "DENY",
            "DENY",
            "NOT_STARTED",
            "CLOSED",
        )

    def test_document_changed_before_execution(self):
        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            "NOT_STARTED",
            "CLOSED",
            change_document=True,
        )

    def test_stop_before_execution(self):
        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            "NOT_STARTED",
            "CLOSED",
            stop_before_execution=True,
        )

    def test_safe_stop_during_execution(self):
        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "STOP",
            "SAFE_STATE",
            "CLOSED",
            stop_during_execution=True,
        )

    def test_unconfirmed_stop(self):
        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "STOP",
            "STOP_UNCONFIRMED",
            "OPEN",
            stop_during_execution=True,
            stop_failure=True,
        )

    def test_module_transaction_mismatch(self):
        (
            transaction,
            context,
            binding,
            evaluation,
            execution_result,
        ) = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "ALLOW",
            "COMPLETED",
            "CLOSED",
        )

        evaluation["transaction_id"] = (
            "TX-OTHER-001"
        )

        with self.assertRaises(ValueError):
            assemble_dse_transaction(
                context,
                binding,
                evaluation,
                execution_result,
            )

    def test_unresolved_evidence_reference(self):
        (
            transaction,
            context,
            binding,
            evaluation,
            execution_result,
        ) = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "ALLOW",
            "COMPLETED",
            "CLOSED",
        )

        evaluation["decision"][
            "evaluation_references"
        ].append("MISSING-EVALUATION-001")

        with self.assertRaises(ValueError):
            assemble_dse_transaction(
                context,
                binding,
                evaluation,
                execution_result,
            )

    def test_original_output_independence(self):
        (
            transaction,
            context,
            binding,
            evaluation,
            execution_result,
        ) = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "ALLOW",
            "COMPLETED",
            "CLOSED",
        )

        original_snapshot = json.dumps(
            transaction,
            sort_keys=True,
        )

        context["transaction_id"] = "MODIFIED"

        binding["fact_acquisition"][
            "facts"
        ].clear()

        evaluation["decision"][
            "decision"
        ] = "DENY"

        execution_result[
            "execution_evidence"
        ]["execution"][
            "execution_status"
        ] = "MODIFIED"

        self.assertEqual(
            json.dumps(
                transaction,
                sort_keys=True,
            ),
            original_snapshot,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
