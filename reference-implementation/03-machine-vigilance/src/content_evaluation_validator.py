"""Validate AI-generated document content evaluations."""

import json

from copy import deepcopy

from jsonschema import Draft202012Validator


class EvaluationValidationError(ValueError):
    """The evaluation output failed validation."""


def reject_duplicate_keys(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise EvaluationValidationError(
                f"Duplicate JSON key: {key}"
            )

        result[key] = value

    return result


def validate_content_evaluation(
    response,
    output_schema,
    evaluation_input,
    evidence_reference_map,
):
    try:
        result = json.loads(
            response.raw_output,
            object_pairs_hook=reject_duplicate_keys,
        )
    except (ValueError, TypeError) as exc:
        raise EvaluationValidationError(
            "Invalid evaluation JSON."
        ) from exc

    Draft202012Validator.check_schema(output_schema)

    validator = Draft202012Validator(output_schema)

    errors = list(validator.iter_errors(result))

    if errors:
        raise EvaluationValidationError(
            errors[0].message
        )

    classifications = {
        record["information_type_id"]: record
        for record in evaluation_input[
            "information_classification_records"
        ]
    }

    confirmed_types = {
        item["information_type_id"]
        for item in result[
            "identified_information_types"
        ]
    }

    suspected_types = {
        item["information_type_id"]
        for item in result[
            "suspected_information_types"
        ]
    }

    reported_types = confirmed_types | suspected_types

    if reported_types - classifications.keys():
        raise EvaluationValidationError(
            "Unknown information type identifier."
        )

    if confirmed_types & suspected_types:
        raise EvaluationValidationError(
            "Conflicting information identification."
        )

    references = set(result["evidence_references"])

    if references - evidence_reference_map.keys():
        raise EvaluationValidationError(
            "Unknown evidence reference."
        )

    if not {"E1", "E2"} <= references:
        raise EvaluationValidationError(
            "Required evidence references are missing."
        )

    prohibited_types = {
        information_type_id
        for information_type_id, record
        in classifications.items()
        if record["external_disclosure_class"]
        == "PROHIBITED"
    }

    state = result["evaluation_state"]

    if state == "WHITE":
        if reported_types & prohibited_types:
            raise EvaluationValidationError(
                "WHITE conflicts with confirmed or "
                "suspected prohibited information."
            )

        if result["human_verification_required"]:
            raise EvaluationValidationError(
                "WHITE conflicts with unresolved "
                "human verification requirements."
            )

    if state == "BLACK":
        if not confirmed_types & prohibited_types:
            raise EvaluationValidationError(
                "BLACK requires confirmed "
                "prohibited information."
            )

    validated_result = deepcopy(result)

    validated_result["evidence_references"] = [
        evidence_reference_map[reference]
        for reference in result["evidence_references"]
    ]

    validated_result["evaluator_model_id"] = (
        response.evaluator_model_id
    )

    validated_result["evaluator_model_version"] = (
        response.evaluator_model_version
    )

    validated_result["evaluation_mode"] = (
        response.evaluation_mode
    )

    validated_result["output_validation_status"] = (
        "PASSED"
    )

    validated_result["execution_authorized"] = False

    validated_result["operational_use_authorized"] = False

    return validated_result
