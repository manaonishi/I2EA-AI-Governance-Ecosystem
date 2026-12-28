"""Execution and outcome evidence for Project Sakura."""

from copy import deepcopy
from datetime import datetime, timezone


def build_execution_evidence(
    evaluation_result,
    lifecycle_result,
):

    transaction_id = evaluation_result.get(
        "transaction_id"
    )

    if not isinstance(transaction_id, str):
        raise ValueError("Invalid transaction identifier.")

    if not transaction_id.strip():
        raise ValueError("Missing transaction identifier.")

    if lifecycle_result.get("transaction_id") != transaction_id:
        raise ValueError("Transaction identifier mismatch.")

    decision = evaluation_result.get("decision", {})
    authority = evaluation_result.get("authority", {})

    for record in (decision, authority):

        if record.get("transaction_id") != transaction_id:
            raise ValueError("Evidence transaction mismatch.")

    decision_id = decision.get("decision_id")

    if not decision_id:
        raise ValueError("Missing decision identifier.")

    if authority.get("decision_id") != decision_id:
        raise ValueError("Authority decision mismatch.")

    authority_id = authority.get("authority_record_id")

    if not authority_id:
        raise ValueError("Missing authority record identifier.")

    if lifecycle_result.get("execution_mode") != "SIMULATED":
        raise ValueError("Unsupported execution mode.")

    recorded_at = datetime.now(timezone.utc).isoformat()

    execution_id = transaction_id + "-EXE-001"
    outcome_id = transaction_id + "-OUT-001"

    execution_record = {
        "execution_id": execution_id,
        "transaction_id": transaction_id,
        "parent_transaction_id": evaluation_result.get(
            "parent_transaction_id"
        ),
        "decision_id": decision_id,
        "authority_record_id": authority_id,
        "upstream_decision": decision.get("decision"),
        "execution_disposition": lifecycle_result[
            "execution_disposition"
        ],
        "execution_status": lifecycle_result[
            "execution_status"
        ],
        "execution_mode": "SIMULATED",
        "started_at": lifecycle_result.get("started_at"),
        "ended_at": lifecycle_result.get("ended_at"),
        "pre_execution_result": deepcopy(
            lifecycle_result.get("pre_execution_result")
        ),
        "runtime_results": deepcopy(
            lifecycle_result.get("runtime_results", [])
        ),
        "step_results": deepcopy(
            lifecycle_result.get("step_results", [])
        ),
        "errors": deepcopy(
            lifecycle_result.get("errors", [])
        ),
        "human_intervention_required": lifecycle_result[
            "human_intervention_required"
        ],
        "execution_authorized": False,
        "operational_use_authorized": False,
        "recorded_at": recorded_at,
    }

    outcome_record = {
        "outcome_id": outcome_id,
        "transaction_id": transaction_id,
        "execution_id": execution_id,
        "decision_id": decision_id,
        "authority_record_id": authority_id,
        "execution_disposition": lifecycle_result[
            "execution_disposition"
        ],
        "execution_status": lifecycle_result[
            "execution_status"
        ],
        "outcome": lifecycle_result["outcome"],
        "execution_mode": "SIMULATED",
        "external_action_performed": False,
        "human_intervention_required": lifecycle_result[
            "human_intervention_required"
        ],
        "operational_use_authorized": False,
        "recorded_at": recorded_at,
    }

    return {
        "transaction_id": transaction_id,
        "execution": execution_record,
        "outcome": outcome_record,
    }
