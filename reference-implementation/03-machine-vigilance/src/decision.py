"""Generate a decision without granting execution authority."""

from datetime import datetime, timezone


def generate_decision(evaluation_result):

    summary = evaluation_result.get(
        "evaluation_summary", {}
    )

    state = summary.get(
        "overall_evaluation_state"
    )

    transaction_id = evaluation_result["transaction_id"]

    if evaluation_result.get(
        "overall_evaluation_performed"
    ) is not True:

        decision = "HOLD"
        rationale = (
            "Overall evaluation has not been completed."
        )

    elif state == "BLACK":

        decision = "DENY"
        rationale = (
            "Established noncompliance prevents "
            "the requested activity."
        )

    elif state == "GRAY":

        decision = "HOLD"
        rationale = (
            "Unresolved evaluation conditions "
            "require further verification."
        )

    elif state == "WHITE":

        decision = "ALLOW"
        rationale = (
            "All applicable evaluation requirements "
            "are satisfied. Execution authority "
            "must be established separately."
        )

    else:

        decision = "HOLD"
        rationale = (
            "A valid overall evaluation state "
            "has not been established."
        )

    return {
        "decision_id":
            f"{transaction_id}-DEC-001",

        "transaction_id":
            transaction_id,

        "parent_transaction_id":
            evaluation_result["parent_transaction_id"],

        "evaluation_configuration_id":
            evaluation_result[
                "evaluation_configuration_id"
            ],

        "evaluation_configuration_version":
            evaluation_result[
                "evaluation_configuration_version"
            ],

        "evaluation_references": [
            evaluation["evaluation_id"]
            for evaluation in evaluation_result.get(
                "evaluations", []
            )
        ],

        "overall_evaluation_state":
            state,

        "decision":
            decision,

        "rationale":
            rationale,

        "decided_at":
            datetime.now(timezone.utc).isoformat(),

        "contains_simulated_evaluation":
            summary.get(
                "contains_simulated_evaluation", False
            ),

        "execution_decision_performed":
            True,

        "execution_authorized":
            False,

        "operational_use_authorized":
            False,
    }
