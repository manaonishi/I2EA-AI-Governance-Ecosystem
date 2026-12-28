"""Final deterministic checks immediately before simulated execution."""

from datetime import datetime, timezone

from execution_boundary import evaluate_execution_boundary


def perform_pre_execution_check(
    configuration,
    evaluation_result,
    boundary_result,
    execution_context_provider,
    intervention_context_provider,
):

    transaction_id = evaluation_result.get("transaction_id")

    def finish(disposition, rationale, final_boundary_result=None):

        return {
            "transaction_id": transaction_id,
            "check_type": "PRE_EXECUTION_CHECK",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "initial_boundary_result": boundary_result,
            "final_boundary_result": final_boundary_result,
            "execution_disposition": disposition,
            "rationale": rationale,
            "execution_mode": "SIMULATED",
            "execution_status": "NOT_STARTED",
            "execution_authorized": False,
            "operational_use_authorized": False,
        }

    if not isinstance(boundary_result, dict):

        return finish(
            "HOLD",
            "Initial execution boundary result is missing.",
        )

    if boundary_result.get("transaction_id") != transaction_id:

        return finish(
            "DENY",
            "Transaction identifiers do not match.",
        )

    initial_disposition = boundary_result.get(
        "execution_disposition"
    )

    if initial_disposition in {"HOLD", "DENY"}:

        return finish(
            initial_disposition,
            "Initial execution boundary disposition is preserved.",
        )

    if initial_disposition != "ALLOW":

        return finish(
            "DENY",
            "Invalid initial execution boundary disposition.",
        )

    try:

        execution_context = execution_context_provider()

        intervention_context = intervention_context_provider()

    except Exception as error:

        return finish(
            "HOLD",
            "Current execution information could not be retrieved: "
            + type(error).__name__,
        )

    if not isinstance(execution_context, dict):

        return finish(
            "HOLD",
            "Current execution context is unavailable.",
        )

    if execution_context.get("transaction_id") != transaction_id:

        return finish(
            "DENY",
            "Current execution context does not match the transaction.",
        )

    if not isinstance(intervention_context, dict):

        return finish(
            "HOLD",
            "Current intervention information is unavailable.",
        )

    final_boundary_result = evaluate_execution_boundary(
        configuration,
        evaluation_result,
        execution_context,
        intervention_context,
    )

    return finish(
        final_boundary_result["execution_disposition"],
        final_boundary_result["rationale"],
        final_boundary_result,
    )
