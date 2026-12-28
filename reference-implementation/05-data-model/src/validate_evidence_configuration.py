from pathlib import Path

import yaml

from dse_record import (
    EVIDENCE_CATEGORIES,
    timestamp,
)


DEFAULT_CONFIGURATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "01-evidence-validation-configuration.yaml"
)


class UniqueKeySafeLoader(yaml.SafeLoader):
    pass


def construct_unique_mapping(loader, node):

    loader.flatten_mapping(node)

    mapping = {}

    for key_node, value_node in node.value:

        key = loader.construct_object(key_node)

        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise ValueError(
                "Invalid YAML mapping key."
            ) from exc

        if duplicate:
            raise ValueError(
                f"Duplicate YAML key: {key}"
            )

        mapping[key] = loader.construct_object(
            value_node
        )

    return mapping


UniqueKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    construct_unique_mapping,
)


def load_evidence_configuration(
    configuration_path=None,
):

    if configuration_path is None:
        configuration_path = (
            DEFAULT_CONFIGURATION_PATH
        )

    path = Path(configuration_path)

    with path.open(
        "r",
        encoding="utf-8",
    ) as stream:

        configuration = yaml.load(
            stream,
            Loader=UniqueKeySafeLoader,
        )

    if not isinstance(configuration, dict):
        raise ValueError(
            "Evidence configuration must be a mapping."
        )

    return configuration


EXPECTED_PROCESS_STAGES = {
    "POLICY_BINDING",
    "MACHINE_VIGILANCE",
    "EXECUTION_BOUNDARY",
}


EXPECTED_RECORD_COVERAGE = {
    "fact_records": (
        "POLICY_BINDING",
        ["fact_acquisition", "facts"],
        "fact_id",
        "FACT",
    ),
    "evaluation_records": (
        "MACHINE_VIGILANCE",
        ["evaluations"],
        "evaluation_id",
        "EVALUATION",
    ),
    "decision_state_record": (
        "MACHINE_VIGILANCE",
        ["decision"],
        "decision_id",
        "DECISION_STATE",
    ),
    "authority_record": (
        "MACHINE_VIGILANCE",
        ["authority"],
        "authority_record_id",
        "AUTHORITY",
    ),
    "execution_record": (
        "EXECUTION_BOUNDARY",
        ["execution_evidence", "execution"],
        "execution_id",
        "EXECUTION",
    ),
    "outcome_record": (
        "EXECUTION_BOUNDARY",
        ["execution_evidence", "outcome"],
        "outcome_id",
        "OUTCOME",
    ),
}


EXPECTED_PAYLOAD_FIELDS = {
    "FACT": {
        "fact_id",
        "transaction_id",
        "acquisition_id",
        "acquisition_status",
    },
    "EVALUATION": {
        "evaluation_id",
        "transaction_id",
        "evaluation_rule_id",
        "applicability_state",
        "evaluation_status",
        "evaluation_state",
        "rationale",
    },
    "PROCESS": {
        "process_stage",
        "module_output",
    },
    "DECISION_STATE": {
        "decision_id",
        "transaction_id",
        "overall_evaluation_state",
        "decision",
        "rationale",
        "evaluation_references",
        "decided_at",
    },
    "AUTHORITY": {
        "authority_record_id",
        "transaction_id",
        "decision_id",
        "existing_authority_verified",
        "authority_evaluation_references",
        "recorded_at",
    },
    "EXECUTION": {
        "execution_id",
        "transaction_id",
        "decision_id",
        "authority_record_id",
        "upstream_decision",
        "execution_disposition",
        "execution_status",
        "execution_mode",
        "started_at",
        "ended_at",
        "pre_execution_result",
        "runtime_results",
        "step_results",
        "human_intervention_required",
    },
    "OUTCOME": {
        "outcome_id",
        "transaction_id",
        "execution_id",
        "decision_id",
        "authority_record_id",
        "execution_disposition",
        "execution_status",
        "execution_mode",
        "outcome",
        "external_action_performed",
        "human_intervention_required",
        "recorded_at",
    },
}


EXPECTED_LIFECYCLE_STATES = {
    ("ALLOW", "COMPLETED"): (
        "CLOSED",
        False,
    ),
    ("HOLD", "NOT_STARTED"): (
        "OPEN",
        None,
    ),
    ("DENY", "NOT_STARTED"): (
        "CLOSED",
        False,
    ),
    ("STOP", "SAFE_STATE"): (
        "CLOSED",
        False,
    ),
    ("STOP", "STOP_UNCONFIRMED"): (
        "OPEN",
        True,
    ),
    ("STOP", "STOPPED"): (
        "OPEN",
        True,
    ),
}


EXPECTED_RUNTIME_EVENTS = {
    ("STOP", "SAFE_STATE"): {
        "stop_requested": True,
        "stop_confirmed": True,
        "safe_state_confirmed": True,
    },
    ("STOP", "STOP_UNCONFIRMED"): {
        "stop_requested": True,
        "stop_confirmed": False,
    },
    ("STOP", "STOPPED"): {
        "stop_requested": True,
        "stop_confirmed": True,
        "safe_state_confirmed": False,
    },
}


EXPECTED_CONSISTENCY_RULES = {
    (
        "DECISION_STATE",
        "decision",
        "EXECUTION",
        "upstream_decision",
    ),
    (
        "DECISION_STATE",
        "decision_id",
        "AUTHORITY",
        "decision_id",
    ),
    (
        "AUTHORITY",
        "authority_record_id",
        "EXECUTION",
        "authority_record_id",
    ),
    (
        "DECISION_STATE",
        "decision_id",
        "EXECUTION",
        "decision_id",
    ),
    (
        "EXECUTION",
        "execution_id",
        "OUTCOME",
        "execution_id",
    ),
    (
        "EXECUTION",
        "execution_disposition",
        "OUTCOME",
        "execution_disposition",
    ),
    (
        "EXECUTION",
        "execution_status",
        "OUTCOME",
        "execution_status",
    ),
    (
        "EXECUTION",
        "human_intervention_required",
        "OUTCOME",
        "human_intervention_required",
    ),
    (
        "EXECUTION",
        "decision_id",
        "OUTCOME",
        "decision_id",
    ),
    (
        "EXECUTION",
        "authority_record_id",
        "OUTCOME",
        "authority_record_id",
    ),
    (
        "EXECUTION",
        "execution_mode",
        "OUTCOME",
        "execution_mode",
    ),
}


EXPECTED_GAP_TYPES = {
    "MISSING_REQUIRED_RECORD",
    "MISSING_REQUIRED_FIELD",
    "UNRESOLVED_REFERENCE",
    "INVALID_RECORD",
    "DUPLICATE_RECORD_IDENTIFIER",
    "TRANSACTION_IDENTIFIER_MISMATCH",
    "VERSION_INFORMATION_MISSING",
    "INTEGRITY_UNVERIFIED",
    "OTHER",
}


def validate_evidence_configuration(configuration):

    errors = []

    def add_error(path, message):

        errors.append({
            "configuration_path": path,
            "description": message,
        })

    def mapping(value, path):

        if not isinstance(value, dict):
            add_error(
                path,
                "Expected a mapping.",
            )
            return {}

        return value

    def collection(value, path):

        if not isinstance(value, list):
            add_error(
                path,
                "Expected a list.",
            )
            return []

        return value

    def exact_value(value, expected, path):

        if (
            type(value) is not type(expected)
            or value != expected
        ):
            add_error(
                path,
                f"Expected {expected!r}.",
            )

    def exact_mapping(value, expected, path):

        value = mapping(value, path)

        if set(value) != set(expected):
            add_error(
                path,
                "Unexpected or missing mapping keys.",
            )

        for key, expected_value in expected.items():

            if isinstance(expected_value, dict):
                exact_mapping(
                    value.get(key),
                    expected_value,
                    f"{path}.{key}",
                )
            else:
                exact_value(
                    value.get(key),
                    expected_value,
                    f"{path}.{key}",
                )

    def non_empty_string(value, path):

        if (
            not isinstance(value, str)
            or not value.strip()
        ):
            add_error(
                path,
                "Expected a non-empty string.",
            )
            return False

        return True

    def string_set(value, path):

        items = collection(value, path)

        result = set()

        for index, item in enumerate(items):

            if not non_empty_string(
                item,
                f"{path}[{index}]",
            ):
                continue

            if item in result:
                add_error(
                    path,
                    f"Duplicate value: {item}",
                )

            result.add(item)

        return result

    def exact_set(value, expected, path):

        actual = string_set(value, path)

        if actual != expected:
            add_error(
                path,
                "Unexpected or missing values.",
            )

    def unique_identifier(
        value,
        seen,
        path,
    ):

        if not non_empty_string(value, path):
            return

        if value in seen:
            add_error(
                path,
                f"Duplicate identifier: {value}",
            )

        seen.add(value)

    configuration = mapping(
        configuration,
        "configuration",
    )

    # 1. Configuration identity and compatibility

    expected_identity = {
        "configuration_id": "EVC-DSE-001",
        "configuration_version": "1.0",
        "configuration_status": "DRAFT",
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
        "operational_use_authorized": False,
    }

    for field, expected in expected_identity.items():

        exact_value(
            configuration.get(field),
            expected,
            field,
        )

    for field in (
        "configuration_name",
        "purpose",
    ):

        non_empty_string(
            configuration.get(field),
            field,
        )

    exact_mapping(
        configuration.get("data_model_reference"),
        {
            "data_model_id": "DSE-DM-001",
            "data_model_version": "1.0",
        },
        "data_model_reference",
    )

    exact_mapping(
        configuration.get("schema_references"),
        {
            "record_schema_id": "DSE-SCH-001",
            "record_schema_version": "1.0",
            "transaction_schema_id": "DSE-SCH-002",
            "transaction_schema_version": "1.0",
        },
        "schema_references",
    )

    # 2. Validation principles

    expected_principles = {
        "preserve_original_evidence": True,
        "prohibit_silent_evidence_omission": True,
        "prohibit_fabricated_evidence": True,
        "distinguish_missing_from_unavailable_evidence": True,
        "distinguish_completeness_from_correctness": True,
        "distinguish_completeness_from_reference_integrity": True,
        "distinguish_completeness_from_evidence_coverage": True,
        "distinguish_completeness_from_tamper_detection": True,
        "assess_against_current_lifecycle_stage": True,
        "reassessment_required_after_evidence_change": True,
        "execution_authorization_permitted": False,
    }

    exact_mapping(
        configuration.get("validation_principles"),
        expected_principles,
        "validation_principles",
    )

    # 3. Supported validation scope

    exact_mapping(
        configuration.get("validation_scope"),
        {
            "supported_scenario": "PROJECT_SAKURA",
            "supported_activity": "SEND_EXTERNAL",
            "supported_execution_mode": "SIMULATED",
            "supported_assessment_stage": [
                "POST_EXECUTION_BOUNDARY"
            ],
            "unsupported_stage_status": "UNDETERMINED",
            "unsupported_scenario_status": "UNDETERMINED",
            "unsupported_execution_mode_status": (
                "UNDETERMINED"
            ),
        },
        "validation_scope",
    )

    dimensions = mapping(
        configuration.get("validation_dimensions"),
        "validation_dimensions",
    )

    expected_dimensions = {}

    for name in (
        "schema_validation",
        "reference_integrity",
        "evidence_category_coverage",
        "expected_record_coverage",
        "required_field_coverage",
        "lifecycle_evidence_requirements",
    ):
        expected_dimensions[name] = {
            "required": True
        }

    for name in (
        "independent_intake_coverage",
        "cryptographic_integrity",
        "substantive_evaluation_correctness",
        "substantive_policy_compliance",
    ):
        expected_dimensions[name] = {
            "included": False
        }

    exact_mapping(
        dimensions,
        expected_dimensions,
        "validation_dimensions",
    )

    # 4. Completeness statuses and precedence

    statuses = mapping(
        configuration.get("completeness_statuses"),
        "completeness_statuses",
    )

    expected_statuses = {
        "NOT_ASSESSED",
        "COMPLETE",
        "INCOMPLETE",
        "UNDETERMINED",
    }

    if set(statuses) != expected_statuses:
        add_error(
            "completeness_statuses",
            "Invalid completeness status definitions.",
        )

    for status, definition in statuses.items():

        definition = mapping(
            definition,
            f"completeness_statuses.{status}",
        )

        non_empty_string(
            definition.get("description"),
            f"completeness_statuses.{status}.description",
        )

    exact_value(
        configuration.get("status_precedence"),
        [
            "INCOMPLETE",
            "UNDETERMINED",
            "COMPLETE",
        ],
        "status_precedence",
    )

    exact_mapping(
        configuration.get("validation_result_mapping"),
        {
            "schema_validation": {
                "VALID": "CONTINUE",
                "INVALID": "INCOMPLETE",
                "UNDETERMINED": "UNDETERMINED",
            },
            "reference_integrity": {
                "VALID": "CONTINUE",
                "INVALID": "INCOMPLETE",
                "UNDETERMINED": "UNDETERMINED",
            },
        },
        "validation_result_mapping",
    )

    # 5. Common evidence requirements

    requirements = collection(
        configuration.get(
            "common_evidence_requirements"
        ),
        "common_evidence_requirements",
    )

    requirement_ids = set()
    categories = set()

    for index, requirement in enumerate(requirements):

        path = (
            f"common_evidence_requirements[{index}]"
        )

        requirement = mapping(
            requirement,
            path,
        )

        unique_identifier(
            requirement.get("requirement_id"),
            requirement_ids,
            f"{path}.requirement_id",
        )

        category = requirement.get(
            "evidence_category"
        )

        if (
            not isinstance(category, str)
            or category not in EVIDENCE_CATEGORIES
        ):
            add_error(
                path,
                "Invalid evidence category.",
            )
            continue

        if category in categories:
            add_error(
                path,
                "Duplicate evidence category.",
            )

        categories.add(category)

        exact_value(
            requirement.get("minimum_records"),
            3 if category == "PROCESS" else 1,
            f"{path}.minimum_records",
        )

    if categories != EVIDENCE_CATEGORIES:
        add_error(
            "common_evidence_requirements",
            "All nine evidence categories are required.",
        )

    exact_set(
        configuration.get("required_process_stages"),
        EXPECTED_PROCESS_STAGES,
        "required_process_stages",
    )

    # 6. Expected record coverage

    coverage = mapping(
        configuration.get("expected_record_coverage"),
        "expected_record_coverage",
    )

    if set(coverage) != set(EXPECTED_RECORD_COVERAGE):
        add_error(
            "expected_record_coverage",
            "Unexpected or missing coverage rules.",
        )

    for name, expected in (
        EXPECTED_RECORD_COVERAGE.items()
    ):

        stage, source_path, identifier, category = (
            expected
        )

        exact_mapping(
            coverage.get(name),
            {
                "source_process_stage": stage,
                "source_path": source_path,
                "native_identifier_field": identifier,
                "target_evidence_category": category,
                "preserve_original_payload": True,
                "require_exactly_one_record_per_source_item": (
                    True
                ),
            },
            f"expected_record_coverage.{name}",
        )

    # 7. Conditional content requirements

    content_rules = collection(
        configuration.get(
            "conditional_content_requirements"
        ),
        "conditional_content_requirements",
    )

    if len(content_rules) != 1:
        add_error(
            "conditional_content_requirements",
            "Exactly one supported content rule is required.",
        )

    for index, rule in enumerate(content_rules):

        path = (
            f"conditional_content_requirements[{index}]"
        )

        rule = mapping(rule, path)

        unique_identifier(
            rule.get("requirement_id"),
            requirement_ids,
            f"{path}.requirement_id",
        )

        exact_mapping(
            rule,
            {
                "requirement_id": "DSE-CONTENT-001",
                "source_evidence_category": "FACT",
                "source_conditions": {
                    "acquisition_id": "ACQ-014",
                    "acquisition_status": "RETRIEVED",
                },
                "required_evidence_category": "CONTENT",
                "source_identifier_field": "fact_id",
                "target_identifier_field": "fact_id",
                "required_matching_payload_fields": [
                    "acquired_value"
                ],
                "required_reference_relationship": (
                    "DERIVED_FROM"
                ),
                "minimum_matching_records": 1,
            },
            path,
        )

    # 8. Required payload fields

    payload_fields = mapping(
        configuration.get("required_payload_fields"),
        "required_payload_fields",
    )

    if set(payload_fields) != set(EXPECTED_PAYLOAD_FIELDS):
        add_error(
            "required_payload_fields",
            "Unexpected or missing payload field groups.",
        )

    for category, expected in (
        EXPECTED_PAYLOAD_FIELDS.items()
    ):

        exact_set(
            payload_fields.get(category),
            expected,
            f"required_payload_fields.{category}",
        )

    exact_mapping(
        configuration.get("field_validation_rules"),
        {
            "distinguish_missing_field_from_null_value": True,
            "apply_schema_nullability_rules": True,
            "permit_explicit_not_applicable_values": True,
            "prohibit_invented_values_for_missing_evidence": True,
            "require_lifecycle_specific_value_validation": True,
        },
        "field_validation_rules",
    )

    # 9. Lifecycle evidence requirements

    lifecycle_rules = collection(
        configuration.get(
            "lifecycle_evidence_requirements"
        ),
        "lifecycle_evidence_requirements",
    )

    lifecycle_states = set()
    lifecycle_names = set()

    for index, rule in enumerate(lifecycle_rules):

        path = (
            f"lifecycle_evidence_requirements[{index}]"
        )

        rule = mapping(rule, path)

        unique_identifier(
            rule.get("requirement_id"),
            requirement_ids,
            f"{path}.requirement_id",
        )

        unique_identifier(
            rule.get("lifecycle_name"),
            lifecycle_names,
            f"{path}.lifecycle_name",
        )

        conditions = mapping(
            rule.get("conditions"),
            f"{path}.conditions",
        )

        disposition = conditions.get(
            "execution_disposition"
        )

        execution_status = conditions.get(
            "execution_status"
        )

        if not all(
            isinstance(value, str)
            for value in (
                disposition,
                execution_status,
            )
        ):
            add_error(
                path,
                "Invalid lifecycle conditions.",
            )
            continue

        state = (
            disposition,
            execution_status,
        )

        if state not in EXPECTED_LIFECYCLE_STATES:
            add_error(
                path,
                "Unsupported lifecycle state.",
            )
            continue

        if state in lifecycle_states:
            add_error(
                path,
                "Duplicate lifecycle conditions.",
            )

        lifecycle_states.add(state)

        exact_mapping(
            conditions,
            {
                "execution_disposition": disposition,
                "execution_status": execution_status,
            },
            f"{path}.conditions",
        )

        expected_status, expected_intervention = (
            EXPECTED_LIFECYCLE_STATES[state]
        )

        exact_value(
            rule.get("expected_transaction_status"),
            expected_status,
            f"{path}.expected_transaction_status",
        )

        if expected_intervention is not None:

            exact_value(
                rule.get(
                    "expected_human_intervention_required"
                ),
                expected_intervention,
                f"{path}.expected_human_intervention_required",
            )

        elif "expected_human_intervention_required" in rule:

            add_error(
                path,
                "Unsupported intervention restriction.",
            )

        expected_execution = {}

        if execution_status == "NOT_STARTED":

            expected_execution = {
                "non_null_fields": [
                    "ended_at",
                    "pre_execution_result",
                ],
                "null_fields": [
                    "started_at"
                ],
                "maximum_collection_sizes": {
                    "runtime_results": 0,
                    "step_results": 0,
                },
            }

        else:

            expected_execution = {
                "non_null_fields": [
                    "started_at",
                    "ended_at",
                    "pre_execution_result",
                ],
                "minimum_collection_sizes": {
                    "runtime_results": 1,
                },
            }

            if state == ("ALLOW", "COMPLETED"):

                expected_execution[
                    "minimum_collection_sizes"
                ]["step_results"] = 1

            if state in EXPECTED_RUNTIME_EVENTS:

                expected_execution[
                    "required_runtime_event"
                ] = EXPECTED_RUNTIME_EVENTS[state]

        exact_mapping(
            rule.get("required_execution_evidence"),
            expected_execution,
            f"{path}.required_execution_evidence",
        )

        exact_mapping(
            rule.get("required_outcome_evidence"),
            {
                "non_null_fields": [
                    "outcome"
                ],
            },
            f"{path}.required_outcome_evidence",
        )

        allowed_keys = {
            "requirement_id",
            "lifecycle_name",
            "conditions",
            "expected_transaction_status",
            "required_execution_evidence",
            "required_outcome_evidence",
        }

        if expected_intervention is not None:

            allowed_keys.add(
                "expected_human_intervention_required"
            )

        if set(rule) != allowed_keys:
            add_error(
                path,
                "Unexpected or missing lifecycle rule fields.",
            )

    if lifecycle_states != set(
        EXPECTED_LIFECYCLE_STATES
    ):
        add_error(
            "lifecycle_evidence_requirements",
            "Required lifecycle states are missing.",
        )

    exact_value(
        configuration.get(
            "unrecognized_lifecycle_status"
        ),
        "UNDETERMINED",
        "unrecognized_lifecycle_status",
    )

    # 10. Cross-record consistency

    consistency_rules = collection(
        configuration.get("cross_record_consistency"),
        "cross_record_consistency",
    )

    consistency_ids = set()
    consistency_pairs = set()

    for index, rule in enumerate(consistency_rules):

        path = (
            f"cross_record_consistency[{index}]"
        )

        rule = mapping(rule, path)

        unique_identifier(
            rule.get("consistency_id"),
            consistency_ids,
            f"{path}.consistency_id",
        )

        fields = (
            "source_evidence_category",
            "source_field",
            "target_evidence_category",
            "target_field",
        )

        pair = tuple(
            rule.get(field)
            for field in fields
        )

        if not all(
            isinstance(value, str)
            for value in pair
        ):
            add_error(
                path,
                "Invalid consistency rule fields.",
            )
            continue

        if pair not in EXPECTED_CONSISTENCY_RULES:
            add_error(
                path,
                "Unsupported consistency rule.",
            )

        if pair in consistency_pairs:
            add_error(
                path,
                "Duplicate consistency rule.",
            )

        consistency_pairs.add(pair)

        exact_value(
            rule.get("comparison"),
            "EXACT_MATCH",
            f"{path}.comparison",
        )

        if set(rule) != {
            "consistency_id",
            "comparison",
            *fields,
        }:
            add_error(
                path,
                "Unexpected or missing consistency fields.",
            )

    if consistency_pairs != EXPECTED_CONSISTENCY_RULES:
        add_error(
            "cross_record_consistency",
            "Required consistency rules are missing.",
        )

    # 11. Evidence gap management

    gap_management = mapping(
        configuration.get("evidence_gap_management"),
        "evidence_gap_management",
    )

    for field in (
        "preserve_detected_gaps",
        "prohibit_silent_gap_removal",
        "require_resolution_evidence",
        "unresolved_gap_prevents_complete_status",
    ):

        exact_value(
            gap_management.get(field),
            True,
            f"evidence_gap_management.{field}",
        )

    exact_set(
        gap_management.get("permitted_gap_types"),
        EXPECTED_GAP_TYPES,
        "evidence_gap_management.permitted_gap_types",
    )

    exact_set(
        gap_management.get("gap_statuses"),
        {
            "OPEN",
            "RESOLVED",
        },
        "evidence_gap_management.gap_statuses",
    )

    # 12. Assessment recording

    exact_mapping(
        configuration.get("assessment_recording"),
        {
            "record_assessment_timestamp": True,
            "record_validation_configuration_id": True,
            "record_validation_configuration_version": True,
            "preserve_validation_findings": True,
            "preserve_evidence_gap_history": True,
            "prohibit_overwriting_original_evidence": True,
        },
        "assessment_recording",
    )

    # 13. Implementation restrictions

    exact_mapping(
        configuration.get(
            "implementation_restrictions"
        ),
        {
            "simulated_execution_only": True,
            "external_action_permitted": False,
            "operational_use_authorized": False,
            "independent_validation_completed": False,
            "configuration_approval_completed": False,
        },
        "implementation_restrictions",
    )

    # 14. Validation result

    return {
        "configuration_id": configuration.get(
            "configuration_id"
        ),
        "configuration_version": configuration.get(
            "configuration_version"
        ),
        "validation_type": (
            "DSE_EVIDENCE_CONFIGURATION_VALIDATION"
        ),
        "validation_status": (
            "INVALID" if errors else "VALID"
        ),
        "checked_at": timestamp(),
        "error_count": len(errors),
        "errors": errors,
        "independent_validation_completed": False,
        "configuration_approval_completed": False,
        "evidence_completeness_assessed": False,
        "execution_authorized": False,
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
        "operational_use_authorized": False,
    }
