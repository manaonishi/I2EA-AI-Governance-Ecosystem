"""Prepare authority evidence without granting execution permission."""

from datetime import datetime, timezone


def generate_authority(evaluation_result):

    transaction_id = evaluation_result["transaction_id"]
    decision = evaluation_result["decision"]

    required_rules = (
        "EVR-001",
        "EVR-002",
    )

    references = []
    verified = True

    for rule_id in required_rules:

        matches = [
            item
            for item in evaluation_result["evaluations"]
            if item["evaluation_rule_id"] == rule_id
        ]

        if len(matches) != 1:
            verified = False
            continue

        evaluation = matches[0]

        references.append({
            "evaluation_id":
                evaluation["evaluation_id"],

            "evaluation_rule_id":
                rule_id,

            "evaluation_state":
                evaluation.get("evaluation_state"),

            "evaluation_status":
                evaluation.get("evaluation_status"),

            "applicability_state":
                evaluation.get("applicability_state"),
        })

        if not (
            evaluation.get("evaluation_state") == "WHITE"
            and evaluation.get("evaluation_status") == "COMPLETED"
            and evaluation.get("applicability_state") == "APPLICABLE"
        ):
            verified = False

    return {
        "authority_record_id":
            f"{transaction_id}-AUT-001",

        "transaction_id":
            transaction_id,

        "parent_transaction_id":
            evaluation_result["parent_transaction_id"],

        "decision_id":
            decision["decision_id"],

        "evaluation_configuration_id":
            evaluation_result["evaluation_configuration_id"],

        "evaluation_configuration_version":
            evaluation_result["evaluation_configuration_version"],

        "authority_evaluation_references":
            references,

        "existing_authority_verified":
            verified,

        "final_human_approval_performed":
            False,

        "contains_simulated_evaluation":
            decision["contains_simulated_evaluation"],

        "recorded_at":
            datetime.now(timezone.utc).isoformat(),

        "execution_authorized":
            False,

        "operational_use_authorized":
            False,
    }
