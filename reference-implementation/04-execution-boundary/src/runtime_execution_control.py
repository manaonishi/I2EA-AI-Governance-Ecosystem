"""Deterministic runtime intervention control for simulated execution."""

from datetime import datetime, timezone

from direct_intervention import check_direct_intervention


def monitor_runtime_execution(
    configuration,
    transaction_id,
    intervention_context_provider,
    stop_execution,
    verify_safe_state,
):

    result = {
        "transaction_id": transaction_id,
        "check_type": "RUNTIME_EXECUTION_CONTROL",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "SIMULATED",
        "execution_status": "IN_PROGRESS",
        "execution_disposition": None,
        "intervention_result": None,
        "stop_requested": False,
        "stop_confirmed": False,
        "safe_state_confirmed": False,
        "human_intervention_required": False,
        "execution_authorized": False,
        "operational_use_authorized": False,
        "errors": [],
    }

    try:

        intervention_context = intervention_context_provider()

        intervention = check_direct_intervention(
            configuration,
            transaction_id,
            intervention_context,
            execution_status="IN_PROGRESS",
        )

    except Exception as error:

        intervention = {
            "disposition": "STOP",
            "intervention_status": "UNVERIFIED",
            "rationale":
                "Runtime intervention information could not be verified.",
            "intervention_references": [],
            "execution_status": "IN_PROGRESS",
        }

        result["errors"].append({
            "stage": "INTERVENTION_CHECK",
            "error_type": type(error).__name__,
        })

    result["intervention_result"] = intervention

    if intervention["disposition"] == "CONTINUE":

        result["execution_disposition"] = "CONTINUE"
        result["rationale"] = intervention["rationale"]

        return result

    result["execution_disposition"] = "STOP"
    result["stop_requested"] = True
    result["rationale"] = intervention["rationale"]

    try:

        result["stop_confirmed"] = (
            stop_execution(transaction_id) is True
        )

    except Exception as error:

        result["errors"].append({
            "stage": "STOP_EXECUTION",
            "error_type": type(error).__name__,
        })

    if not result["stop_confirmed"]:

        result["execution_status"] = "STOP_UNCONFIRMED"
        result["human_intervention_required"] = True

        return result

    result["execution_status"] = "STOPPED"

    try:

        result["safe_state_confirmed"] = (
            verify_safe_state(transaction_id) is True
        )

    except Exception as error:

        result["errors"].append({
            "stage": "SAFE_STATE_VERIFICATION",
            "error_type": type(error).__name__,
        })

    if result["safe_state_confirmed"]:

        result["execution_status"] = "SAFE_STATE"

    else:

        result["human_intervention_required"] = True

    return result
