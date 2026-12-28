"""Check additional execution conditions."""


ADDITIONAL_CONDITIONS = {
    "mandatory_waiting_period": "MANDATORY_WAITING_PERIOD",
    "external_verification": "EXTERNAL_VERIFICATION",
    "final_human_approval": "FINAL_HUMAN_APPROVAL",
}


def evaluate_additional_conditions(configuration):

    results = []

    for key, condition_type in ADDITIONAL_CONDITIONS.items():

        settings = configuration.get(key)

        if (
            not isinstance(settings, dict)
            or type(settings.get("required")) is not bool
        ):
            results.append({
                "condition_type": condition_type,
                "required": None,
                "status": "UNVERIFIED",
                "rationale":
                    "Additional condition configuration is invalid.",
            })

            continue

        required = settings["required"]

        if required is False:
            results.append({
                "condition_type": condition_type,
                "required": False,
                "status": "NOT_REQUIRED",
                "rationale":
                    "This condition is not required by the configuration.",
            })

        else:
            results.append({
                "condition_type": condition_type,
                "required": True,
                "status": "UNVERIFIED",
                "rationale":
                    "Required independent verification is not implemented.",
            })

    return results


def check_additional_conditions(configuration):

    results = evaluate_additional_conditions(
        configuration
    )

    if any(
        result["status"] == "UNVERIFIED"
        for result in results
    ):
        return {
            "disposition": "HOLD",
            "rationale":
                "Additional execution conditions remain unverified.",
            "condition_results": results,
        }

    return {
        "disposition": "CHECK_DIRECT_INTERVENTION",
        "rationale":
            "No additional execution conditions remain outstanding.",
        "condition_results": results,
    }
