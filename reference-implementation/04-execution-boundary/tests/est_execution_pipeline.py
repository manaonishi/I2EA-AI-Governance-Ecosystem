"""End-to-end execution pipeline tests for Project Sakura."""

import unittest
from unittest.mock import patch

import test_integrated_execution as upstream_tests

from execution_pipeline import run_execution_pipeline
from simulated_execution import SimulatedExecution


class ExecutionPipelineTests(unittest.TestCase):

    def run_case(
        self,
        context_name,
        mock_name,
        expected_decision,
        expected_disposition,
        expected_status,
        expected_outcome,
        change_document=False,
        stop_before_execution=False,
        stop_during_execution=False,
        stop_failure=False,
    ):

        upstream = upstream_tests.IntegratedExecutionTests()
        upstream.setUp()

        context, evaluation = upstream.evaluate_upstream(
            context_name,
            mock_name,
        )

        execution_context = upstream.build_execution_context(
            context
        )

        self.assertEqual(
            evaluation["evaluated_context"],
            execution_context,
        )

        self.assertEqual(
            evaluation["decision"]["decision"],
            expected_decision,
        )

        transaction_id = context["transaction_id"]

        execution = SimulatedExecution(total_steps=3)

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

            if not stop_required:

                return {
                    "retrieval_status": "RETRIEVED",
                    "instructions": [],
                }

            return {
                "retrieval_status": "RETRIEVED",
                "instructions": [
                    {
                        "intervention_id": "INT-TEST-001",
                        "transaction_id": transaction_id,
                        "issuer_id": "ISSUER-TEST-001",
                        "issuer_authorized": True,
                        "action": "STOP",
                        "active": True,
                    }
                ],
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

                result = run()

        else:

            result = run()

        boundary = result["boundary_result"]
        lifecycle = result["lifecycle_result"]
        evidence = result["execution_evidence"]

        execution_record = evidence["execution"]
        outcome_record = evidence["outcome"]

        for record in (
            result,
            boundary,
            lifecycle,
            evidence,
            execution_record,
            outcome_record,
        ):

            self.assertEqual(
                record["transaction_id"],
                transaction_id,
            )

        self.assertEqual(
            boundary["execution_disposition"],
            expected_decision,
        )

        for record in (
            lifecycle,
            execution_record,
            outcome_record,
        ):

            self.assertEqual(
                record["execution_disposition"],
                expected_disposition,
            )

            self.assertEqual(
                record["execution_status"],
                expected_status,
            )

        self.assertEqual(
            lifecycle["outcome"],
            expected_outcome,
        )

        self.assertEqual(
            outcome_record["outcome"],
            expected_outcome,
        )

        self.assertEqual(
            execution_record["upstream_decision"],
            expected_decision,
        )

        self.assertEqual(
            evaluation["decision"]["decision"],
            expected_decision,
        )

        for record in (
            execution_record,
            outcome_record,
        ):

            self.assertEqual(
                record["decision_id"],
                evaluation["decision"]["decision_id"],
            )

            self.assertEqual(
                record["authority_record_id"],
                evaluation["authority"][
                    "authority_record_id"
                ],
            )

            self.assertEqual(
                record["execution_mode"],
                "SIMULATED",
            )

            self.assertIs(
                record["operational_use_authorized"],
                False,
            )

            self.assertEqual(
                record["human_intervention_required"],
                lifecycle["human_intervention_required"],
            )

        self.assertEqual(
            outcome_record["execution_id"],
            execution_record["execution_id"],
        )

        self.assertEqual(
            execution_record["execution_id"],
            transaction_id + "-EXE-001",
        )

        self.assertEqual(
            outcome_record["outcome_id"],
            transaction_id + "-OUT-001",
        )

        self.assertEqual(
            execution_record["pre_execution_result"],
            lifecycle["pre_execution_result"],
        )

        self.assertEqual(
            execution_record["runtime_results"],
            lifecycle["runtime_results"],
        )

        self.assertEqual(
            execution_record["step_results"],
            lifecycle["step_results"],
        )

        self.assertEqual(
            execution_record["errors"],
            lifecycle["errors"],
        )

        self.assertIs(
            outcome_record["external_action_performed"],
            False,
        )

        for record in (
            result,
            boundary,
            lifecycle,
            execution_record,
        ):

            self.assertIs(
                record["execution_authorized"],
                False,
            )

            self.assertIs(
                record["operational_use_authorized"],
                False,
            )

        if expected_status == "NOT_STARTED":

            self.assertEqual(
                execution.status,
                "NOT_STARTED",
            )

            self.assertEqual(
                execution.completed_steps,
                0,
            )

            self.assertEqual(
                execution.events,
                [],
            )

            self.assertIsNone(
                execution_record["started_at"]
            )

            self.assertEqual(
                execution_record["step_results"],
                [],
            )

        return result, execution

    def test_compliant_document_completed(self):

        result, execution = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "ALLOW",
            "COMPLETED",
            "SIMULATED_EXECUTION_COMPLETED",
        )

        self.assertEqual(
            execution.completed_steps,
            3,
        )

        self.assertEqual(
            execution.status,
            "COMPLETED",
        )

    def test_unresolved_document_held(self):

        self.run_case(
            "05-noncompliant-content-context.json",
            "02-mock-gray-response.json",
            "HOLD",
            "HOLD",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

    def test_prohibited_document_denied(self):

        self.run_case(
            "05-noncompliant-content-context.json",
            "03-mock-black-response.json",
            "DENY",
            "DENY",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

    def test_document_changed_before_execution(self):

        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
            change_document=True,
        )

    def test_stop_before_execution(self):

        self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "DENY",
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
            stop_before_execution=True,
        )

    def test_stop_during_execution(self):

        result, execution = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "STOP",
            "SAFE_STATE",
            "EXECUTION_INTERRUPTED",
            stop_during_execution=True,
        )

        self.assertEqual(
            execution.completed_steps,
            1,
        )

        self.assertEqual(
            execution.status,
            "STOPPED",
        )

        runtime = result["execution_evidence"][
            "execution"
        ]["runtime_results"][-1]

        self.assertIs(
            runtime["stop_confirmed"],
            True,
        )

        self.assertIs(
            runtime["safe_state_confirmed"],
            True,
        )

    def test_stop_confirmation_failure(self):

        result, execution = self.run_case(
            "01-transaction-context.json",
            "01-mock-white-response.json",
            "ALLOW",
            "STOP",
            "STOP_UNCONFIRMED",
            "EXECUTION_INTERRUPTED",
            stop_during_execution=True,
            stop_failure=True,
        )

        self.assertEqual(
            execution.completed_steps,
            1,
        )

        self.assertEqual(
            execution.status,
            "IN_PROGRESS",
        )

        evidence = result["execution_evidence"]

        self.assertIs(
            evidence["execution"][
                "human_intervention_required"
            ],
            True,
        )

        self.assertIs(
            evidence["outcome"][
                "human_intervention_required"
            ],
            True,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
