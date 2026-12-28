"""Integrated execution pipeline for Project Sakura."""

from execution_boundary import evaluate_execution_boundary
from execution_lifecycle import run_execution_lifecycle
from execution_evidence import build_execution_evidence
from simulated_execution import SimulatedExecution


def run_execution_pipeline(
    configuration,
    evaluation_result,
    execution_context,
    intervention_context,
    execution_context_provider,
    intervention_context_provider,
    simulated_execution=None,
    max_steps=10,
):

    if simulated_execution is None:

        simulated_execution = SimulatedExecution()

    boundary_result = evaluate_execution_boundary(
        configuration,
        evaluation_result,
        execution_context,
        intervention_context,
    )

    lifecycle_result = run_execution_lifecycle(
        configuration,
        evaluation_result,
        boundary_result,
        execution_context_provider,
        intervention_context_provider,
        simulated_execution,
        max_steps=max_steps,
    )

    evidence_result = build_execution_evidence(
        evaluation_result,
        lifecycle_result,
    )

    return {
        "transaction_id": evaluation_result.get(
            "transaction_id"
        ),
        "execution_mode": "SIMULATED",
        "boundary_result": boundary_result,
        "lifecycle_result": lifecycle_result,
        "execution_evidence": evidence_result,
        "execution_authorized": False,
        "operational_use_authorized": False,
    }
