"""Deterministic execution boundary for Project Sakura."""

from datetime import datetime, timezone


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
