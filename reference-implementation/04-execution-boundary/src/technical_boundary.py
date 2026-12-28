"""Independent deterministic technical boundary checks."""


def check_authorized_device(execution_context, authorization):

    device_id = execution_context.get("device_id")
    authorized_devices = authorization.get(
        "authorized_device_ids"
    )

    if not device_id or authorized_devices is None:
        return {
            "status": "UNVERIFIED",
            "rationale": "Device authorization information is missing.",
        }

    if not isinstance(authorized_devices, list):
        return {
            "status": "UNVERIFIED",
            "rationale": "Device authorization information is invalid.",
        }

    if device_id not in authorized_devices:
        return {
            "status": "FAIL",
            "rationale": "The execution device is not authorized.",
        }

    return {
        "status": "PASS",
        "rationale": "The execution device is authorized.",
    }


def check_authorized_ai_model(execution_context, authorization):

    model_id = execution_context.get("model_id")
    model_version = execution_context.get("model_version")

    authorized_models = authorization.get(
        "authorized_ai_models"
    )

    if (
        not model_id
        or not model_version
        or authorized_models is None
    ):
        return {
            "status": "UNVERIFIED",
            "rationale": "AI model authorization information is missing.",
        }

    if (
        not isinstance(authorized_models, list)
        or not all(
            isinstance(item, dict)
            and item.get("model_id")
            and item.get("model_version")
            for item in authorized_models
        )
    ):
        return {
            "status": "UNVERIFIED",
            "rationale": "AI model authorization information is invalid.",
        }

    for model in authorized_models:

        if (
            model["model_id"] == model_id
            and model["model_version"] == model_version
        ):
            return {
                "status": "PASS",
                "rationale": "The AI model and version are authorized.",
            }

    return {
        "status": "FAIL",
        "rationale": "The AI model or version is not authorized.",
    }


TECHNICAL_CHECKS = {
    "AUTHORIZED_DEVICE": check_authorized_device,
    "AUTHORIZED_AI_MODEL": check_authorized_ai_model,
}


def evaluate_technical_conditions(
    configuration,
    execution_context,
    authorization,
):

    results = []

    conditions = configuration[
        "technical_boundary"
    ]["conditions"]

    for condition in conditions:

        condition_type = condition["condition_type"]

        evaluator = TECHNICAL_CHECKS.get(condition_type)

        if evaluator is None:
            result = {
                "status": "UNVERIFIED",
                "rationale": "Technical condition is not supported.",
            }

        else:
            result = evaluator(
                execution_context,
                authorization,
            )

        results.append({
            "condition_id": condition["condition_id"],
            "condition_type": condition_type,
            "required": condition["required"],
            "failure_disposition":
                condition["failure_disposition"],
            **result,
        })

    return results
