"""Coordinate AI-based document content evaluation."""

import json

from pathlib import Path

from ai_evaluation_adapter import AIEvaluationRequest
from content_evaluation_input import (
    build_content_evaluation_input,
)
from content_evaluation_validator import (
    validate_content_evaluation,
)


def load_evaluation_resource(config_path, reference):
    base = Path(config_path).resolve().parent
    path = (base / reference).resolve()

    if not path.is_relative_to(base):
        raise ValueError(
            "Evaluation resource is outside "
            "the configuration directory."
        )

    return path.read_text(encoding="utf-8")


def evaluate_document_content(
    candidate,
    rule,
    evidence,
    previous,
    config_path,
    adapter,
):
    identification = previous.get("EVR-017")

    if (
        identification is None
        or identification.get("evaluation_state")
        != "WHITE"
    ):
        raise ValueError(
            "Document identification must be "
            "established before content evaluation."
        )

    configuration = rule["ai_evaluation_configuration"]

    for acquisition_id in configuration[
        "required_fact_acquisitions"
    ]:
        fact = evidence.get(acquisition_id)

        if fact["acquisition_status"] != "RETRIEVED":
            raise ValueError(
                f"Required evidence unavailable: "
                f"{acquisition_id}"
            )

    evaluation_input, reference_map = (
        build_content_evaluation_input(
            candidate,
            rule,
            evidence,
        )
    )

    prompt = load_evaluation_resource(
        config_path,
        configuration["prompt"]["reference"],
    )

    output_schema = json.loads(
        load_evaluation_resource(
            config_path,
            configuration["output_schema"]["reference"],
        )
    )

    request = AIEvaluationRequest(
        prompt=prompt,
        evaluation_input=evaluation_input,
        output_schema=output_schema,
    )

    response = adapter.evaluate(request)

    result = validate_content_evaluation(
        response,
        output_schema,
        evaluation_input,
        reference_map,
    )

    result["prompt_id"] = (
        configuration["prompt"]["prompt_id"]
    )

    result["prompt_version"] = (
        configuration["prompt"]["version"]
    )

    result["output_schema_id"] = (
        configuration["output_schema"]["schema_id"]
    )

    result["output_schema_version"] = (
        configuration["output_schema"]["version"]
    )

    result["execution_authorized"] = False
    result["operational_use_authorized"] = False

    return result
