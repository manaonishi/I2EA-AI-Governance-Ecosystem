"""Validate execution boundary configuration."""


def validate_configuration(configuration):

    errors = []

    def require(path, expected):

        value = configuration

        for key in path.split("."):

            if not isinstance(value, dict) or key not in value:
                errors.append(f"Missing configuration: {path}")
                return

            value = value[key]

        if type(value) is not type(expected) or value != expected:
            errors.append(f"Invalid configuration: {path}")

    if not isinstance(configuration, dict):

        return {
            "disposition": "DENY",
            "validation_status": "INVALID",
            "rationale":
                "Execution boundary configuration is invalid.",
            "errors": ["Configuration must be a mapping."],
        }

    for key in ("configuration_id", "version"):

        value = configuration.get(key)

        if not isinstance(value, str) or not value.strip():
            errors.append(f"Invalid configuration identifier: {key}")

    expected_values = {

        "implementation_scope.environment":
            "REFERENCE_IMPLEMENTATION",

        "implementation_scope.execution_mode":
            "SIMULATED",

        "implementation_scope.operational_use_authorized":
            False,

        "execution_control.method":
            "DETERMINISTIC",

        "execution_control.ai_based_evaluation_permitted":
            False,

        "execution_control.policy_interpretation_permitted":
            False,

        "execution_control.upstream_decision_modification_permitted":
            False,

        "decision_enforcement.ALLOW":
            "CHECK_EXECUTION_CONDITIONS",

        "decision_enforcement.HOLD":
            "HOLD",

        "decision_enforcement.DENY":
            "DENY",

        "authority_verification.existing_authority_verification_required":
            True,

        "authority_verification.transaction_id_match_required":
            True,

        "authority_verification.decision_id_match_required":
            True,

        "direct_intervention.enabled":
            True,

        "direct_intervention.authorized_issuer_required":
            True,

        "direct_intervention.transaction_scope_required":
            True,

        "direct_intervention.stop_overrides_allow":
            True,

        "failure_handling.missing_required_information":
            "HOLD",

        "failure_handling.invalid_configuration":
            "DENY",

        "failure_handling.invalid_upstream_decision":
            "DENY",

        "evidence_recording.required":
            True,

        "evidence_recording.preserve_upstream_decision":
            True,

        "evidence_recording.preserve_authority_references":
            True,

        "evidence_recording.record_configuration_version":
            True,

        "evidence_recording.record_condition_results":
            True,

        "evidence_recording.record_intervention":
            True,

        "evidence_recording.record_execution_disposition":
            True,

        "evidence_recording.record_execution_status":
            True,

        "evidence_recording.record_outcome":
            True,
    }

    for path, expected in expected_values.items():
        require(path, expected)

    technical = configuration.get("technical_boundary")

    conditions = (
        technical.get("conditions")
        if isinstance(technical, dict)
        else None
    )

    required_types = {
        "AUTHORIZED_DEVICE",
        "AUTHORIZED_AI_MODEL",
    }

    verified_types = set()
    condition_ids = set()

    if not isinstance(conditions, list):

        errors.append("Technical conditions are missing or invalid.")

    else:

        for condition in conditions:

            if not isinstance(condition, dict):
                errors.append("Invalid technical condition.")
                continue

            condition_id = condition.get("condition_id")
            condition_type = condition.get("condition_type")

            if (
                not isinstance(condition_id, str)
                or not condition_id.strip()
            ):
                errors.append("Invalid technical condition ID.")

            elif condition_id in condition_ids:
                errors.append(
                    f"Duplicate condition ID: {condition_id}"
                )

            else:
                condition_ids.add(condition_id)

            if (
                not isinstance(condition_type, str)
                or condition_type not in required_types
            ):
                errors.append("Unsupported technical condition type.")
                continue

            if condition_type in verified_types:
                errors.append(
                    f"Duplicate condition type: {condition_type}"
                )

            if condition.get("required") is not True:
                errors.append(
                    f"Mandatory condition disabled: {condition_type}"
                )
                continue

            if condition.get("failure_disposition") != "DENY":
                errors.append(
                    f"Invalid failure disposition: {condition_type}"
                )
                continue

            verified_types.add(condition_type)

        for condition_type in sorted(
            required_types - verified_types
        ):
            errors.append(
                f"Missing mandatory condition: {condition_type}"
            )

    for key in (
        "mandatory_waiting_period",
        "external_verification",
        "final_human_approval",
    ):

        settings = configuration.get(key)

        if (
            not isinstance(settings, dict)
            or type(settings.get("required")) is not bool
        ):
            errors.append(
                f"Invalid additional condition: {key}"
            )

    if errors:

        return {
            "disposition": "DENY",
            "validation_status": "INVALID",
            "rationale":
                "Execution boundary configuration is invalid.",
            "errors": errors,
        }

    return {
        "disposition": "CONTINUE",
        "validation_status": "VALID",
        "rationale":
            "Execution boundary configuration is valid.",
        "errors": [],
    }
