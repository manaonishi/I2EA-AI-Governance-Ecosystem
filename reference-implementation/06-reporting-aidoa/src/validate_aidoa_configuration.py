import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml


BASE_DIR = Path(__file__).resolve().parents[1]

DEFAULT_DICTIONARY_PATH = (
    BASE_DIR / "dictionary" / "01-aidoa-sample-dictionary.yaml"
)

DEFAULT_MAPPING_PATH = (
    BASE_DIR / "config" / "01-dse-aidoa-mapping.yaml"
)

SUPPORTED_METHODS = {
    "DIRECT",
    "RULE_BASED",
    "ASSESSMENT_BASED",
}

SUPPORTED_OPERATORS = {
    "EQUALS",
    "IN",
    "EXISTS",
    "NOT_NULL",
}

SUPPORTED_EVIDENCE_CATEGORIES = {
    "CONTENT",
    "FACT",
    "POLICY",
    "EVALUATION",
    "PROCESS",
    "DECISION_STATE",
    "AUTHORITY",
    "EXECUTION",
    "OUTCOME",
}

SUPPORTED_AXES = {
    "activity_classification",
    "risk_classification",
    "evaluation_classification",
    "execution_classification",
    "vigilance_classification",
}


class UniqueKeySafeLoader(yaml.SafeLoader):
    pass


def construct_unique_mapping(loader, node):
    loader.flatten_mapping(node)
    result = {}

    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)

        try:
            duplicate = key in result
        except TypeError as exc:
            raise ValueError("Unhashable YAML mapping key.") from exc

        if duplicate:
            raise ValueError(f"Duplicate YAML key: {key!r}")

        result[key] = loader.construct_object(value_node)

    return result


UniqueKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    construct_unique_mapping,
)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def load_yaml_mapping(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        data = yaml.load(handle, Loader=UniqueKeySafeLoader)

    if not isinstance(data, dict):
        raise ValueError("YAML root must be a mapping.")

    return data


def load_aidoa_dictionary(path=DEFAULT_DICTIONARY_PATH):
    return load_yaml_mapping(path)


def load_mapping_configuration(path=DEFAULT_MAPPING_PATH):
    return load_yaml_mapping(path)


def nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def validate_aidoa_configuration(dictionary, configuration):
    errors = []
    code_index = {}
    axis_ids = set()
    rule_ids = set()
    referenced_codes = set()

    def error(path, description):
        errors.append({
            "configuration_path": path,
            "description": description,
        })

    def require_mapping(value, path):
        if not isinstance(value, dict):
            error(path, "Expected a mapping.")
            return {}
        return value

    def require_list(value, path):
        if not isinstance(value, list):
            error(path, "Expected a list.")
            return []
        return value

    def require_string(value, path):
        if not nonempty_string(value):
            error(path, "Expected a non-empty string.")
            return False
        return True

    def require_string_list(value, path, allow_empty=False):
        items = require_list(value, path)

        if not items and not allow_empty:
            error(path, "At least one item is required.")

        seen = set()

        for index, item in enumerate(items):
            if require_string(item, f"{path}[{index}]"):
                if item in seen:
                    error(path, f"Duplicate item: {item}")
                seen.add(item)

        return items

    def require_false(mapping, key, path):
        if mapping.get(key) is not False:
            error(
                f"{path}.{key}",
                "Expected explicit boolean false.",
            )

    def validate_scope(document, path):
        scope = require_mapping(
            document.get("implementation_scope"),
            f"{path}.implementation_scope",
        )

        expected = {
            "environment": "REFERENCE_IMPLEMENTATION",
            "scenario": "PROJECT_SAKURA",
            "execution_mode": "SIMULATED",
        }

        for key, value in expected.items():
            if scope.get(key) != value:
                error(
                    f"{path}.implementation_scope.{key}",
                    f"Expected {value}.",
                )

        require_false(
            scope,
            "operational_use_authorized",
            f"{path}.implementation_scope",
        )

    def validate_code(entry, axis_name, path):
        entry = require_mapping(entry, path)
        code = entry.get("code")

        valid_code = require_string(code, f"{path}.code")

        for field in ("name", "definition"):
            require_string(entry.get(field), f"{path}.{field}")

        for field in (
            "inclusion_criteria",
            "exclusion_criteria",
        ):
            require_string_list(
                entry.get(field),
                f"{path}.{field}",
            )

        if valid_code:
            if code in code_index:
                error(path, f"Duplicate dictionary code: {code}")
            else:
                code_index[code] = {
                    "axis": axis_name,
                    "entry": entry,
                }

    def validate_target_code(code, axis_name, path):
        if not require_string(code, path):
            return

        if code not in code_index:
            error(path, f"Unknown dictionary code: {code}")
            return

        if code_index[code]["axis"] != axis_name:
            error(
                path,
                f"Code {code} belongs to a different axis.",
            )
            return

        referenced_codes.add(code)

    def validate_category(value, path):
        if (
            not isinstance(value, str)
            or value not in SUPPORTED_EVIDENCE_CATEGORIES
        ):
            error(path, "Unsupported evidence category.")

    def validate_conditions(conditions, path):
        conditions = require_list(conditions, path)

        if not conditions:
            error(path, "At least one condition is required.")

        for index, condition in enumerate(conditions):
            item_path = f"{path}[{index}]"
            condition = require_mapping(condition, item_path)

            require_string(
                condition.get("field"),
                f"{item_path}.field",
            )

            operator = condition.get("operator")

            if (
                not isinstance(operator, str)
                or operator not in SUPPORTED_OPERATORS
            ):
                error(
                    f"{item_path}.operator",
                    "Unsupported condition operator.",
                )
                continue

            if operator == "EQUALS":
                expected_fields = {
                    "field", "operator", "value"
                }

            elif operator == "IN":
                expected_fields = {
                    "field", "operator", "values"
                }

                values = require_list(
                    condition.get("values"),
                    f"{item_path}.values",
                )

                if not values:
                    error(
                        f"{item_path}.values",
                        "IN requires at least one value.",
                    )

                serialized = []

                for value in values:
                    try:
                        serialized.append(
                            json.dumps(
                                value,
                                sort_keys=True,
                                allow_nan=False,
                            )
                        )
                    except (TypeError, ValueError):
                        error(
                            f"{item_path}.values",
                            "Condition value is not JSON-compatible.",
                        )

                if len(serialized) != len(set(serialized)):
                    error(
                        f"{item_path}.values",
                        "Duplicate condition values.",
                    )

            else:
                expected_fields = {"field", "operator"}

            if set(condition) != expected_fields:
                error(
                    item_path,
                    "Unexpected or missing condition fields.",
                )

            if operator == "EQUALS" and "value" in condition:
                try:
                    json.dumps(
                        condition["value"],
                        allow_nan=False,
                    )
                except (TypeError, ValueError):
                    error(
                        f"{item_path}.value",
                        "Condition value is not JSON-compatible.",
                    )

    def validate_rule(
        rule,
        axis_name,
        path,
        inherited_method=None,
    ):
        rule = require_mapping(rule, path)
        rule_id = rule.get("rule_id")

        if require_string(rule_id, f"{path}.rule_id"):
            if rule_id in rule_ids:
                error(path, f"Duplicate mapping rule: {rule_id}")
            rule_ids.add(rule_id)

        validate_target_code(
            rule.get("target_code"),
            axis_name,
            f"{path}.target_code",
        )

        require_string(
            rule.get("rationale"),
            f"{path}.rationale",
        )

        method = rule.get("method", inherited_method)

        if (
            not isinstance(method, str)
            or method not in SUPPORTED_METHODS
        ):
            error(
                f"{path}.method",
                "Unsupported mapping method.",
            )
            return

        if (
            inherited_method is not None
            and method != inherited_method
        ):
            error(
                f"{path}.method",
                "Rule method conflicts with axis method.",
            )

        if method == "DIRECT":
            error(
                f"{path}.method",
                "DIRECT mapping must use an axis value mapping.",
            )

        if "source_category" in rule:
            validate_category(
                rule["source_category"],
                f"{path}.source_category",
            )

        if "required_evidence_categories" in rule:
            categories = require_string_list(
                rule["required_evidence_categories"],
                f"{path}.required_evidence_categories",
            )

            for category in categories:
                validate_category(
                    category,
                    f"{path}.required_evidence_categories",
                )

        if "required_source_type" in rule:
            require_string(
                rule["required_source_type"],
                f"{path}.required_source_type",
            )

        if "required_transaction_activity" in rule:
            require_string(
                rule["required_transaction_activity"],
                f"{path}.required_transaction_activity",
            )

        if "conditions" in rule:
            validate_conditions(
                rule["conditions"],
                f"{path}.conditions",
            )

        if method == "ASSESSMENT_BASED":
            require_string_list(
                rule.get("assessment_requirements"),
                f"{path}.assessment_requirements",
            )

        elif "assessment_requirements" in rule:
            error(
                path,
                "Assessment requirements require "
                "ASSESSMENT_BASED mapping.",
            )

        if method == "RULE_BASED":
            selectors = {
                "conditions",
                "required_transaction_activity",
                "required_evidence_categories",
            }

            if not selectors.intersection(rule):
                error(
                    path,
                    "Rule-based mapping requires evidence conditions.",
                )

        if axis_name == "activity_classification":
            validate_category(
                rule.get("source_category"),
                f"{path}.source_category",
            )

        if axis_name == "risk_classification":
            if "required_evidence_categories" not in rule:
                error(
                    path,
                    "Risk mapping requires evidence categories.",
                )

        if axis_name == "vigilance_classification":
            if method != "ASSESSMENT_BASED":
                error(
                    path,
                    "Vigilance classification requires assessment.",
                )

    # ---------------------------------------------------------
    # Dictionary validation
    # ---------------------------------------------------------

    dictionary = require_mapping(dictionary, "dictionary")

    for field in (
        "dictionary_id",
        "dictionary_name",
        "version",
        "status",
    ):
        require_string(
            dictionary.get(field),
            f"dictionary.{field}",
        )

    if dictionary.get("status") != "PROVISIONAL":
        error(
            "dictionary.status",
            "Reference dictionary must remain provisional.",
        )

    validate_scope(dictionary, "dictionary")

    research_status = require_mapping(
        dictionary.get("research_status"),
        "dictionary.research_status",
    )

    for field in (
        "finalized_standard",
        "independent_validation_completed",
        "cross_industry_validation_completed",
        "operational_approval_completed",
    ):
        require_false(
            research_status,
            field,
            "dictionary.research_status",
        )

    namespace = require_mapping(
        dictionary.get("code_namespace"),
        "dictionary.code_namespace",
    )

    prefix = namespace.get("prefix")

    require_string(prefix, "dictionary.code_namespace.prefix")

    for field in (
        "official_aidoa_codes",
        "globally_standardized_codes",
    ):
        require_false(
            namespace,
            field,
            "dictionary.code_namespace",
        )

    axes = require_mapping(
        dictionary.get("classification_axes"),
        "dictionary.classification_axes",
    )

    if set(axes) != SUPPORTED_AXES:
        error(
            "dictionary.classification_axes",
            "Classification axes do not match the supported structure.",
        )

    for axis_name, axis in axes.items():
        path = f"dictionary.classification_axes.{axis_name}"
        axis = require_mapping(axis, path)
        axis_id = axis.get("axis_id")

        if require_string(axis_id, f"{path}.axis_id"):
            if axis_id in axis_ids:
                error(path, f"Duplicate axis ID: {axis_id}")
            axis_ids.add(axis_id)

        for field in ("name", "description"):
            require_string(axis.get(field), f"{path}.{field}")

        if axis_name == "activity_classification":
            categories = require_list(
                axis.get("categories"),
                f"{path}.categories",
            )

            category_ids = set()

            for index, category in enumerate(categories):
                category_path = f"{path}.categories[{index}]"

                category = require_mapping(
                    category,
                    category_path,
                )

                category_id = category.get("category_id")

                if require_string(
                    category_id,
                    f"{category_path}.category_id",
                ):
                    if category_id in category_ids:
                        error(
                            category_path,
                            f"Duplicate category ID: {category_id}",
                        )
                    category_ids.add(category_id)

                for field in ("name", "definition"):
                    require_string(
                        category.get(field),
                        f"{category_path}.{field}",
                    )

                codes = require_list(
                    category.get("codes"),
                    f"{category_path}.codes",
                )

                if not codes:
                    error(category_path, "Category has no codes.")

                for code_index_number, entry in enumerate(codes):
                    validate_code(
                        entry,
                        axis_name,
                        f"{category_path}.codes[{code_index_number}]",
                    )

            if not categories:
                error(path, "Activity categories are required.")

        else:
            codes = require_list(
                axis.get("codes"),
                f"{path}.codes",
            )

            if not codes:
                error(path, "Classification axis has no codes.")

            for index, entry in enumerate(codes):
                validate_code(
                    entry,
                    axis_name,
                    f"{path}.codes[{index}]",
                )

    if nonempty_string(prefix):
        for code in code_index:
            if not code.startswith(f"{prefix}-"):
                error(
                    "dictionary.code_namespace",
                    f"Code outside dictionary namespace: {code}",
                )

    # ---------------------------------------------------------
    # Mapping configuration validation
    # ---------------------------------------------------------

    configuration = require_mapping(
        configuration,
        "configuration",
    )

    for field in (
        "configuration_id",
        "configuration_name",
        "version",
        "status",
    ):
        require_string(
            configuration.get(field),
            f"configuration.{field}",
        )

    if configuration.get("status") != "DRAFT":
        error(
            "configuration.status",
            "Reference mapping configuration must remain a draft.",
        )

    validate_scope(configuration, "configuration")

    dictionary_reference = require_mapping(
        configuration.get("dictionary_reference"),
        "configuration.dictionary_reference",
    )

    expected_reference = {
        "dictionary_id": dictionary.get("dictionary_id"),
        "dictionary_version": dictionary.get("version"),
    }

    for field, expected in expected_reference.items():
        if (
            not nonempty_string(expected)
            or dictionary_reference.get(field) != expected
        ):
            error(
                f"configuration.dictionary_reference.{field}",
                "Dictionary reference mismatch.",
            )

    data_model_reference = require_mapping(
        configuration.get("data_model_reference"),
        "configuration.data_model_reference",
    )

    expected_model = {
        "data_model_id": "DSE-DM-001",
        "data_model_version": "1.0",
        "record_schema_id": "DSE-SCH-001",
        "record_schema_version": "1.0",
        "transaction_schema_id": "DSE-SCH-002",
        "transaction_schema_version": "1.0",
    }

    for field, expected in expected_model.items():
        if data_model_reference.get(field) != expected:
            error(
                f"configuration.data_model_reference.{field}",
                f"Expected {expected}.",
            )

    methods = require_list(
        configuration.get("mapping_methods"),
        "configuration.mapping_methods",
    )

    method_ids = set()

    for index, method in enumerate(methods):
        path = f"configuration.mapping_methods[{index}]"
        method = require_mapping(method, path)
        method_id = method.get("method_id")

        if require_string(method_id, f"{path}.method_id"):
            if method_id in method_ids:
                error(path, f"Duplicate mapping method: {method_id}")
            method_ids.add(method_id)

        require_string(
            method.get("definition"),
            f"{path}.definition",
        )

    if method_ids != SUPPORTED_METHODS:
        error(
            "configuration.mapping_methods",
            "Mapping methods do not match supported methods.",
        )

    operators = require_string_list(
        configuration.get("supported_condition_operators"),
        "configuration.supported_condition_operators",
    )

    valid_operators = {
        item for item in operators
        if isinstance(item, str)
    }

    if valid_operators != SUPPORTED_OPERATORS:
        error(
            "configuration.supported_condition_operators",
            "Condition operators do not match supported operators.",
        )

    statuses = require_string_list(
        configuration.get("mapping_statuses"),
        "configuration.mapping_statuses",
    )

    valid_statuses = {
        item for item in statuses
        if isinstance(item, str)
    }

    if valid_statuses != {
        "MAPPED",
        "UNMAPPED",
        "UNDETERMINED",
    }:
        error(
            "configuration.mapping_statuses",
            "Invalid mapping status definitions.",
        )

    mapping_rules = require_mapping(
        configuration.get("mapping_rules"),
        "configuration.mapping_rules",
    )

    if set(mapping_rules) != SUPPORTED_AXES:
        error(
            "configuration.mapping_rules",
            "Mapping axes do not match supported axes.",
        )

    # Activity mapping rules

    activity_rules = require_list(
        mapping_rules.get("activity_classification"),
        "configuration.mapping_rules.activity_classification",
    )

    for index, rule in enumerate(activity_rules):
        validate_rule(
            rule,
            "activity_classification",
            "configuration.mapping_rules."
            f"activity_classification[{index}]",
        )

    # Risk mapping rules

    risk_path = "configuration.mapping_rules.risk_classification"

    risk = require_mapping(
        mapping_rules.get("risk_classification"),
        risk_path,
    )

    if risk.get("classification_unit") != "TRANSACTION":
        error(
            f"{risk_path}.classification_unit",
            "Risk classification must use the transaction unit.",
        )

    risk_rules = require_list(
        risk.get("rules"),
        f"{risk_path}.rules",
    )

    for index, rule in enumerate(risk_rules):
        validate_rule(
            rule,
            "risk_classification",
            f"{risk_path}.rules[{index}]",
        )

    # Direct evaluation and execution mappings

    direct_axes = {
        "evaluation_classification": {
            "category": "EVALUATION",
            "source_field": "payload.evaluation_state",
            "dictionary_field": "source_state",
            "values": {"WHITE", "GRAY", "BLACK"},
        },
        "execution_classification": {
            "category": "EXECUTION",
            "source_field": "payload.execution_disposition",
            "dictionary_field": "source_disposition",
            "values": {"ALLOW", "HOLD", "DENY", "STOP"},
        },
    }

    for axis_name, expected in direct_axes.items():
        path = f"configuration.mapping_rules.{axis_name}"

        axis = require_mapping(
            mapping_rules.get(axis_name),
            path,
        )

        expected_fields = {
            "classification_unit": "EVIDENCE_RECORD",
            "source_category": expected["category"],
            "source_field": expected["source_field"],
            "method": "DIRECT",
        }

        for field, value in expected_fields.items():
            if axis.get(field) != value:
                error(
                    f"{path}.{field}",
                    f"Expected {value}.",
                )

        value_mapping = require_mapping(
            axis.get("value_mapping"),
            f"{path}.value_mapping",
        )

        if set(value_mapping) != expected["values"]:
            error(
                f"{path}.value_mapping",
                "Source state coverage is incomplete or invalid.",
            )

        used_codes = set()

        for source_value, target_code in value_mapping.items():
            item_path = f"{path}.value_mapping.{source_value}"

            validate_target_code(
                target_code,
                axis_name,
                item_path,
            )

            if not nonempty_string(target_code):
                continue

            if target_code in used_codes:
                error(
                    item_path,
                    "Duplicate direct mapping target.",
                )

            used_codes.add(target_code)

            if target_code in code_index:
                entry = code_index[target_code]["entry"]

                if (
                    entry.get(expected["dictionary_field"])
                    != source_value
                ):
                    error(
                        item_path,
                        "Source value conflicts with dictionary definition.",
                    )

        require_string_list(
            axis.get("preserve_fields"),
            f"{path}.preserve_fields",
        )

    # Vigilance mapping rules

    vigilance_path = (
        "configuration.mapping_rules.vigilance_classification"
    )

    vigilance = require_mapping(
        mapping_rules.get("vigilance_classification"),
        vigilance_path,
    )

    if vigilance.get("classification_unit") != "EVENT":
        error(
            f"{vigilance_path}.classification_unit",
            "Vigilance classification must use the event unit.",
        )

    if vigilance.get("method") != "ASSESSMENT_BASED":
        error(
            f"{vigilance_path}.method",
            "Vigilance mapping requires separate assessment.",
        )

    vigilance_rules = require_list(
        vigilance.get("rules"),
        f"{vigilance_path}.rules",
    )

    for index, rule in enumerate(vigilance_rules):
        validate_rule(
            rule,
            "vigilance_classification",
            f"{vigilance_path}.rules[{index}]",
            inherited_method="ASSESSMENT_BASED",
        )

    # ---------------------------------------------------------
    # Reference implementation restrictions
    # ---------------------------------------------------------

    dictionary_limits = require_mapping(
        dictionary.get("limitations"),
        "dictionary.limitations",
    )

    for field in (
        "finalized_classification_standard",
        "external_reporting_authorized",
        "operational_use_authorized",
    ):
        require_false(
            dictionary_limits,
            field,
            "dictionary.limitations",
        )

    mapping_limits = require_mapping(
        configuration.get("limitations"),
        "configuration.limitations",
    )

    for field in (
        "finalized_aidoa_standard",
        "independent_validation_completed",
        "operational_approval_completed",
        "operational_use_authorized",
    ):
        require_false(
            mapping_limits,
            field,
            "configuration.limitations",
        )

    reporting = require_mapping(
        configuration.get("reporting_separation"),
        "configuration.reporting_separation",
    )

    require_false(
        reporting,
        "external_submission_authorized",
        "configuration.reporting_separation",
    )

    unmapped_codes = sorted(
        set(code_index) - referenced_codes
    )

    return {
        "validation_type": "AIDOA_CONFIGURATION_VALIDATION",
        "validation_status": "INVALID" if errors else "VALID",
        "checked_at": timestamp(),
        "dictionary_id": dictionary.get("dictionary_id"),
        "dictionary_version": dictionary.get("version"),
        "configuration_id": configuration.get("configuration_id"),
        "configuration_version": configuration.get("version"),
        "classification_axis_count": len(axes),
        "dictionary_code_count": len(code_index),
        "explicit_mapping_rule_count": len(rule_ids),
        "referenced_dictionary_code_count": len(referenced_codes),
        "unmapped_dictionary_codes": unmapped_codes,
        "error_count": len(errors),
        "errors": errors,
        "substantive_classification_validated": False,
        "dse_field_paths_verified": False,
        "mapping_execution_tested": False,
        "independent_validation_completed": False,
        "configuration_approval_completed": False,
        "execution_authorized": False,
        "external_reporting_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": "REFERENCE_IMPLEMENTATION",
    }


def main():
    parser = argparse.ArgumentParser(
        description="Validate AIDOA reference configuration."
    )

    parser.add_argument(
        "--dictionary",
        type=Path,
        default=DEFAULT_DICTIONARY_PATH,
    )

    parser.add_argument(
        "--configuration",
        type=Path,
        default=DEFAULT_MAPPING_PATH,
    )

    args = parser.parse_args()

    try:
        dictionary = load_aidoa_dictionary(args.dictionary)
        configuration = load_mapping_configuration(
            args.configuration
        )

        result = validate_aidoa_configuration(
            dictionary,
            configuration,
        )

    except (OSError, ValueError, yaml.YAMLError) as exc:
        result = {
            "validation_type": "AIDOA_CONFIGURATION_VALIDATION",
            "validation_status": "INVALID",
            "checked_at": timestamp(),
            "error_count": 1,
            "errors": [{
                "configuration_path": "input_files",
                "description": str(exc),
            }],
            "substantive_classification_validated": False,
            "dse_field_paths_verified": False,
            "mapping_execution_tested": False,
            "independent_validation_completed": False,
            "configuration_approval_completed": False,
            "execution_authorized": False,
            "external_reporting_authorized": False,
            "operational_use_authorized": False,
            "implementation_environment": "REFERENCE_IMPLEMENTATION",
        }

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        )
    )

    return 0 if result["validation_status"] == "VALID" else 1


if __name__ == "__main__":
    raise SystemExit(main())
