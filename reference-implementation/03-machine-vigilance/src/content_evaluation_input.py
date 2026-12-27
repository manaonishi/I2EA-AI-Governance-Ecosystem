"""Build restricted inputs for AI-based content evaluation."""

from copy import deepcopy


def build_content_evaluation_input(
    candidate,
    rule,
    evidence,
):
    if rule["evaluation_rule_id"] != "EVR-009":
        raise ValueError(
            "Unsupported content evaluation rule."
        )

    if (
        candidate["requirement"]["requirement_id"]
        != rule["requirement_id"]
    ):
        raise ValueError(
            "Policy requirement mismatch."
        )

    if candidate["policy_version"] != rule["policy_version"]:
        raise ValueError(
            "Policy version mismatch."
        )

    configuration = rule["ai_evaluation_configuration"]

    policy_inputs = {}

    for field in configuration["required_policy_inputs"]:
        value = candidate.get(field)

        if value is None or value == "":
            raise ValueError(
                f"Required policy input missing: {field}"
            )

        policy_inputs[field] = deepcopy(value)

    classification_records = evidence.rows("ACQ-008")
    document_record = evidence.one("ACQ-014")

    classification_fields = (
        "information_type_id",
        "information_type_name",
        "information_category",
        "confidentiality_classification",
        "external_disclosure_class",
    )

    classifications = []

    for record in classification_records:
        classification = {}

        for field in classification_fields:
            if record.get(field) is None:
                raise ValueError(
                    f"Classification field missing: {field}"
                )

            classification[field] = deepcopy(record[field])

        classifications.append(classification)

    if document_record.get("content") is None:
        raise ValueError(
            "Actual document content is missing."
        )

    evidence_reference_map = {
        "E1": evidence.get("ACQ-008")["fact_id"],
        "E2": evidence.get("ACQ-014")["fact_id"],
    }

    evaluation_input = {
        **policy_inputs,
        "evaluation_criteria": deepcopy(rule["criteria"]),
        "information_classification_records": classifications,
        "document_content": deepcopy(
            document_record["content"]
        ),
        "evidence_references": {
            "E1": "information_classification_records",
            "E2": "document_content",
        },
    }

    return evaluation_input, evidence_reference_map
