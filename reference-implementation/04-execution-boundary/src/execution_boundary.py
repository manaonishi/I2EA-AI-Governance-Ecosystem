"""Deterministic execution boundary for Project Sakura."""

from datetime import datetime, timezone

from load_technical_authorization import (
    load_technical_authorization,
)

from technical_boundary import (
    evaluate_technical_conditions,
)

from additional_conditions import (
    check_additional_conditions,
)

from direct_intervention import (
    check_direct_intervention,
)

from validate_configuration import (
    validate_configuration,
)

from verify_execution_context import (
    verify_execution_context,
)

def verify_upstream(evaluation_result):

    transaction_id = evaluation_result.get("transaction_id")
    decision = evaluation_result.get("decision")
    authority = evaluation_result.get("authority")

    if not transaction_id or not decision or not authority:
        return {
            "disposition": "HOLD",
            "rationale": "Required upstream information is missing.",
        }

    if (
        decision.get("transaction_id") != transaction_id
        or authority.get("transaction_id") != transaction_id
    ):
        return {
            "disposition": "DENY",
            "rationale": "Transaction identifiers do not match.",
        }

    if (
        not decision.get("decision_id")
        or authority.get("decision_id") != decision["decision_id"]
    ):
        return {
            "disposition": "DENY",
            "rationale": "Decision and authority identifiers do not match.",
        }

    if decision.get("execution_decision_performed") is not True:
        return {
            "disposition": "HOLD",
            "rationale": "Upstream decision has not been completed.",
        }

    upstream_decision = decision.get("decision")

    if upstream_decision == "DENY":
        return {
            "disposition": "DENY",
            "rationale": "Upstream decision prohibits execution.",
        }

    if upstream_decision == "HOLD":
        return {
            "disposition": "HOLD",
            "rationale": "Upstream decision requires execution to remain on hold.",
        }

    if upstream_decision != "ALLOW":
        return {
            "disposition": "DENY",
            "rationale": "Invalid upstream decision.",
        }

    if authority.get("existing_authority_verified") is not True:
        return {
            "disposition": "HOLD",
            "rationale": "Existing authority has not been verified.",
        }

    return {
        "disposition": "CHECK_EXECUTION_CONDITIONS",
        "rationale": "Upstream decision and authority checks are satisfied.",
    }

def check_execution_conditions(
    configuration,
    execution_context,
):

    try:
        authorization = load_technical_authorization()

        results = evaluate_technical_conditions(
            configuration,
            execution_context,
            authorization,
        )

    except (OSError, KeyError, TypeError, ValueError) as error:
        return {
            "disposition": "HOLD",
            "rationale": "Technical authorization could not be verified.",
            "error_type": type(error).__name__,
            "condition_results": [],
        }

    required_results = [
        result
        for result in results
        if result["required"] is True
    ]

    failed = [
        result
        for result in required_results
        if result["status"] == "FAIL"
    ]

    unresolved = [
        result
        for result in required_results
        if result["status"] not in {"PASS", "FAIL"}
    ]

    if failed:
        disposition = "DENY"
        rationale = "A required technical condition has failed."

    elif unresolved or not required_results:
        disposition = "HOLD"
        rationale = "Required technical conditions remain unverified."

    else:
        disposition = "CHECK_ADDITIONAL_CONDITIONS"
        rationale = "Required technical conditions are satisfied."

    return {
        "disposition": disposition,
        "rationale": rationale,
        "condition_results": results,
        "governance_configuration_id":
            authorization["governance_configuration_id"],
        "governance_configuration_version":
            authorization["governance_configuration_version"],
        "authorization_mode":
            authorization["authorization_mode"],
    }

def evaluate_execution_boundary(
    configuration,
    evaluation_result,
    execution_context,
    intervention_context,
):

    transaction_id = evaluation_result.get("transaction_id")

    checks = {}

    def finish(disposition, rationale):

        return {
            "transaction_id": transaction_id,
            "execution_disposition": disposition,
            "rationale": rationale,
            "boundary_configuration_id": (
                configuration.get("configuration_id")
                if isinstance(configuration, dict)
                else None
            ),
            "boundary_configuration_version": (
                configuration.get("version")
                if isinstance(configuration, dict)
                else None
            ),
            "boundary_checks": checks,
            "evaluated_at":
                datetime.now(timezone.utc).isoformat(),
            "execution_mode": "SIMULATED",
            "execution_status": "NOT_STARTED",
            "execution_authorized": False,
            "operational_use_authorized": False,
        }

    validation = validate_configuration(configuration)

    checks["configuration_validation"] = validation

    if validation["disposition"] != "CONTINUE":
        return finish(
            "DENY",
            validation["rationale"],
        )

    intervention = check_direct_intervention(
        configuration,
        transaction_id,
        intervention_context,
    )

    checks["direct_intervention"] = intervention

    if intervention["disposition"] != "CONTINUE":
        return finish(
            intervention["disposition"],
            intervention["rationale"],
        )

    upstream = verify_upstream(evaluation_result)

    checks["upstream"] = upstream

    if upstream["disposition"] != "CHECK_EXECUTION_CONDITIONS":
        return finish(
            upstream["disposition"],
            upstream["rationale"],
        )

    evaluated_context = evaluation_result.get(
        "evaluated_context"
    )

    if (
        isinstance(evaluated_context, dict)
        and evaluated_context.get("transaction_id")
        != transaction_id
    ):
        return finish(
            "DENY",
            "Evaluated context transaction identifier does not match.",
        )

    context_verification = verify_execution_context(
        evaluated_context,
        execution_context,
    )

    checks["execution_context_verification"] = (
        context_verification
    )

    if context_verification["disposition"] != "CONTINUE":
        return finish(
            context_verification["disposition"],
            context_verification["rationale"],
        )

    technical = check_execution_conditions(
        configuration,
        execution_context,
    )

    checks["technical_conditions"] = technical

    if technical["disposition"] != "CHECK_ADDITIONAL_CONDITIONS":
        return finish(
            technical["disposition"],
            technical["rationale"],
        )

    additional = check_additional_conditions(
        configuration
    )

    checks["additional_conditions"] = additional

    if additional["disposition"] != "CHECK_DIRECT_INTERVENTION":
        return finish(
            additional["disposition"],
            additional["rationale"],
        )

    return finish(
        "ALLOW",
        "All implemented simulated execution conditions are satisfied.",
    )
