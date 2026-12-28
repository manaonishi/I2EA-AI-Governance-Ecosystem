import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import yaml


SRC_DIR = Path(__file__).resolve().parents[1] / "src"

sys.path.insert(0, str(SRC_DIR))

from validate_aidoa_configuration import (
    load_yaml_mapping,
    load_aidoa_dictionary,
    load_mapping_configuration,
    validate_aidoa_configuration,
)


class AIDOAConfigurationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.original_dictionary = load_aidoa_dictionary()
        cls.original_configuration = load_mapping_configuration()

    def setUp(self):
        self.dictionary = deepcopy(self.original_dictionary)
        self.configuration = deepcopy(
            self.original_configuration
        )

    def validate(self):
        return validate_aidoa_configuration(
            self.dictionary,
            self.configuration,
        )

    def assert_invalid(self, expected_message=None):
        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "INVALID",
        )

        self.assertGreater(result["error_count"], 0)

        self.assertEqual(
            result["error_count"],
            len(result["errors"]),
        )

        if expected_message is not None:
            messages = [
                item["description"]
                for item in result["errors"]
            ]

            self.assertTrue(
                any(
                    expected_message in message
                    for message in messages
                ),
                messages,
            )

        self.assertFalse(
            result["operational_use_authorized"]
        )

        self.assertFalse(
            result["execution_authorized"]
        )

        self.assertFalse(
            result["external_reporting_authorized"]
        )

        return result

    def activity_rules(self):
        return self.configuration[
            "mapping_rules"
        ]["activity_classification"]

    def risk_rules(self):
        return self.configuration[
            "mapping_rules"
        ]["risk_classification"]["rules"]

    def vigilance_rules(self):
        return self.configuration[
            "mapping_rules"
        ]["vigilance_classification"]["rules"]

    def evaluation_mapping(self):
        return self.configuration[
            "mapping_rules"
        ]["evaluation_classification"]["value_mapping"]

    def execution_mapping(self):
        return self.configuration[
            "mapping_rules"
        ]["execution_classification"]["value_mapping"]

    def dictionary_axis(self, axis):
        return self.dictionary[
            "classification_axes"
        ][axis]

    def load_temporary_yaml(self, content):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.yaml"

            path.write_text(
                content,
                encoding="utf-8",
            )

            return load_yaml_mapping(path)

    # ---------------------------------------------------------
    # 1. Valid configuration
    # ---------------------------------------------------------

    def test_original_configuration_is_valid(self):
        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
            result["errors"],
        )

        self.assertEqual(result["error_count"], 0)

    def test_dictionary_identifier_and_version(self):
        result = self.validate()

        self.assertEqual(
            result["dictionary_id"],
            "AIDOA-PS-001",
        )

        self.assertEqual(
            result["dictionary_version"],
            "0.1",
        )

    def test_mapping_identifier_and_version(self):
        result = self.validate()

        self.assertEqual(
            result["configuration_id"],
            "AIDOA-MAP-PS-001",
        )

        self.assertEqual(
            result["configuration_version"],
            "0.1",
        )

    def test_original_dictionary_code_count(self):
        result = self.validate()

        self.assertEqual(
            result["classification_axis_count"],
            5,
        )

        self.assertEqual(
            result["dictionary_code_count"],
            28,
        )

    def test_original_mapping_rule_count(self):
        result = self.validate()

        self.assertEqual(
            result["explicit_mapping_rule_count"],
            21,
        )

    def test_all_original_codes_are_referenced(self):
        result = self.validate()

        self.assertEqual(
            result["referenced_dictionary_code_count"],
            28,
        )

        self.assertEqual(
            result["unmapped_dictionary_codes"],
            [],
        )

    def test_validation_does_not_modify_inputs(self):
        dictionary_before = deepcopy(self.dictionary)

        configuration_before = deepcopy(
            self.configuration
        )

        self.validate()

        self.assertEqual(
            self.dictionary,
            dictionary_before,
        )

        self.assertEqual(
            self.configuration,
            configuration_before,
        )

    def test_validation_does_not_establish_approval(self):
        result = self.validate()

        fields = [
            "substantive_classification_validated",
            "dse_field_paths_verified",
            "mapping_execution_tested",
            "independent_validation_completed",
            "configuration_approval_completed",
            "execution_authorized",
            "external_reporting_authorized",
            "operational_use_authorized",
        ]

        for field in fields:
            with self.subTest(field=field):
                self.assertIs(result[field], False)

    # ---------------------------------------------------------
    # 2. YAML loading
    # ---------------------------------------------------------

    def test_valid_yaml_mapping(self):
        result = self.load_temporary_yaml(
            "dictionary_id: TEST\n"
            'version: "0.1"\n'
        )

        self.assertEqual(
            result["dictionary_id"],
            "TEST",
        )

    def test_duplicate_yaml_root_key(self):
        with self.assertRaisesRegex(
            ValueError,
            "Duplicate YAML key",
        ):
            self.load_temporary_yaml(
                "dictionary_id: FIRST\n"
                "dictionary_id: SECOND\n"
            )

    def test_duplicate_nested_yaml_key(self):
        with self.assertRaisesRegex(
            ValueError,
            "Duplicate YAML key",
        ):
            self.load_temporary_yaml(
                "classification:\n"
                "  code: FIRST\n"
                "  code: SECOND\n"
            )

    def test_yaml_list_root_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "YAML root must be a mapping",
        ):
            self.load_temporary_yaml(
                "- FIRST\n"
                "- SECOND\n"
            )

    def test_empty_yaml_rejected(self):
        with self.assertRaises(ValueError):
            self.load_temporary_yaml("")

    def test_invalid_yaml_syntax_rejected(self):
        with self.assertRaises(yaml.YAMLError):
            self.load_temporary_yaml(
                "classification: [FIRST, SECOND\n"
            )

    def test_unsafe_yaml_tag_rejected(self):
        with self.assertRaises(yaml.YAMLError):
            self.load_temporary_yaml(
                "value: !!python/object:builtins.object {}\n"
            )

    def test_missing_yaml_file_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.yaml"

            with self.assertRaises(FileNotFoundError):
                load_yaml_mapping(path)

    # ---------------------------------------------------------
    # 3. Dictionary identity and scope
    # ---------------------------------------------------------

    def test_dictionary_identifier_mismatch(self):
        self.configuration[
            "dictionary_reference"
        ]["dictionary_id"] = "UNKNOWN-DICTIONARY"

        self.assert_invalid(
            "Dictionary reference mismatch"
        )

    def test_dictionary_version_mismatch(self):
        self.configuration[
            "dictionary_reference"
        ]["dictionary_version"] = "9.9"

        self.assert_invalid(
            "Dictionary reference mismatch"
        )

    def test_numeric_dictionary_version_rejected(self):
        self.dictionary["version"] = 0.1

        self.assert_invalid(
            "Expected a non-empty string"
        )

    def test_missing_dictionary_identifier(self):
        del self.dictionary["dictionary_id"]

        self.assert_invalid(
            "Expected a non-empty string"
        )

    def test_nonprovisional_dictionary_rejected(self):
        self.dictionary["status"] = "FINAL"

        self.assert_invalid(
            "Reference dictionary must remain provisional"
        )

    def test_wrong_scenario_rejected(self):
        self.dictionary[
            "implementation_scope"
        ]["scenario"] = "OTHER_SCENARIO"

        self.assert_invalid(
            "Expected PROJECT_SAKURA"
        )

    def test_real_execution_mode_rejected(self):
        self.configuration[
            "implementation_scope"
        ]["execution_mode"] = "REAL"

        self.assert_invalid(
            "Expected SIMULATED"
        )

    # ---------------------------------------------------------
    # 4. Dictionary structure
    # ---------------------------------------------------------

    def test_missing_classification_axis(self):
        del self.dictionary[
            "classification_axes"
        ]["risk_classification"]

        self.assert_invalid(
            "Classification axes do not match"
        )

    def test_unsupported_classification_axis(self):
        self.dictionary[
            "classification_axes"
        ]["unknown_classification"] = {
            "axis_id": "UNKNOWN",
            "name": "Unknown",
            "description": "Unsupported classification.",
            "codes": [],
        }

        self.assert_invalid(
            "Classification axes do not match"
        )

    def test_duplicate_axis_identifier(self):
        self.dictionary_axis(
            "risk_classification"
        )["axis_id"] = self.dictionary_axis(
            "activity_classification"
        )["axis_id"]

        self.assert_invalid(
            "Duplicate axis ID"
        )

    def test_duplicate_activity_category_identifier(self):
        categories = self.dictionary_axis(
            "activity_classification"
        )["categories"]

        categories[1]["category_id"] = (
            categories[0]["category_id"]
        )

        self.assert_invalid(
            "Duplicate category ID"
        )

    def test_duplicate_dictionary_code(self):
        codes = self.dictionary_axis(
            "risk_classification"
        )["codes"]

        codes.append(deepcopy(codes[0]))

        self.assert_invalid(
            "Duplicate dictionary code"
        )

    def test_duplicate_code_across_axes(self):
        risk_codes = self.dictionary_axis(
            "risk_classification"
        )["codes"]

        evaluation_codes = self.dictionary_axis(
            "evaluation_classification"
        )["codes"]

        risk_codes[0]["code"] = (
            evaluation_codes[0]["code"]
        )

        self.assert_invalid(
            "Duplicate dictionary code"
        )

    def test_missing_code_definition(self):
        del self.dictionary_axis(
            "risk_classification"
        )["codes"][0]["definition"]

        self.assert_invalid(
            "Expected a non-empty string"
        )

    def test_empty_inclusion_criteria(self):
        self.dictionary_axis(
            "risk_classification"
        )["codes"][0]["inclusion_criteria"] = []

        self.assert_invalid(
            "At least one item is required"
        )

    def test_empty_exclusion_criteria(self):
        self.dictionary_axis(
            "risk_classification"
        )["codes"][0]["exclusion_criteria"] = []

        self.assert_invalid(
            "At least one item is required"
        )

    def test_code_outside_namespace(self):
        self.dictionary_axis(
            "risk_classification"
        )["codes"][0]["code"] = "OTHER-RSK-001"

        self.assert_invalid(
            "Code outside dictionary namespace"
        )

    # ---------------------------------------------------------
    # 5. Mapping rules
    # ---------------------------------------------------------

    def test_duplicate_mapping_rule_identifier(self):
        rules = self.activity_rules()

        rules[1]["rule_id"] = rules[0]["rule_id"]

        self.assert_invalid(
            "Duplicate mapping rule"
        )

    def test_unknown_target_code(self):
        self.activity_rules()[0][
            "target_code"
        ] = "PS-UNKNOWN-001"

        self.assert_invalid(
            "Unknown dictionary code"
        )

    def test_target_code_from_wrong_axis(self):
        self.activity_rules()[0][
            "target_code"
        ] = "PS-RSK-001"

        self.assert_invalid(
            "belongs to a different axis"
        )

    def test_unsupported_mapping_method(self):
        self.activity_rules()[0][
            "method"
        ] = "UNSUPPORTED"

        self.assert_invalid(
            "Unsupported mapping method"
        )

    def test_direct_method_in_explicit_rule_rejected(self):
        self.activity_rules()[0][
            "method"
        ] = "DIRECT"

        self.assert_invalid(
            "DIRECT mapping must use an axis value mapping"
        )

    def test_missing_mapping_rationale(self):
        del self.activity_rules()[0]["rationale"]

        self.assert_invalid(
            "Expected a non-empty string"
        )

    def test_unsupported_evidence_category(self):
        self.activity_rules()[0][
            "source_category"
        ] = "UNKNOWN_CATEGORY"

        self.assert_invalid(
            "Unsupported evidence category"
        )

    def test_missing_activity_source_category(self):
        del self.activity_rules()[0]["source_category"]

        self.assert_invalid(
            "Unsupported evidence category"
        )

    def test_missing_risk_evidence_categories(self):
        del self.risk_rules()[0][
            "required_evidence_categories"
        ]

        self.assert_invalid(
            "Risk mapping requires evidence categories"
        )

    def test_invalid_risk_classification_unit(self):
        self.configuration[
            "mapping_rules"
        ]["risk_classification"][
            "classification_unit"
        ] = "EVENT"

        self.assert_invalid(
            "Risk classification must use the transaction unit"
        )

    def test_rule_based_mapping_without_conditions(self):
        del self.activity_rules()[0]["conditions"]

        self.assert_invalid(
            "Rule-based mapping requires evidence conditions"
        )

    # ---------------------------------------------------------
    # 6. Condition operators
    # ---------------------------------------------------------

    def test_unsupported_condition_operator(self):
        self.activity_rules()[0]["conditions"][0][
            "operator"
        ] = "UNKNOWN_OPERATOR"

        self.assert_invalid(
            "Unsupported condition operator"
        )

    def test_missing_equals_value(self):
        condition = self.activity_rules()[0][
            "conditions"
        ][1]

        del condition["value"]

        self.assert_invalid(
            "Unexpected or missing condition fields"
        )

    def test_empty_in_operator_values(self):
        self.activity_rules()[0]["conditions"] = [
            {
                "field": "payload.activity",
                "operator": "IN",
                "values": [],
            }
        ]

        self.assert_invalid(
            "IN requires at least one value"
        )

    def test_duplicate_in_operator_values(self):
        self.activity_rules()[0]["conditions"] = [
            {
                "field": "payload.activity",
                "operator": "IN",
                "values": [
                    "SEND_EXTERNAL",
                    "SEND_EXTERNAL",
                ],
            }
        ]

        self.assert_invalid(
            "Duplicate condition values"
        )

    def test_exists_with_unexpected_value(self):
        self.activity_rules()[0]["conditions"][0][
            "value"
        ] = True

        self.assert_invalid(
            "Unexpected or missing condition fields"
        )

    def test_empty_condition_field(self):
        self.activity_rules()[0]["conditions"][0][
            "field"
        ] = ""

        self.assert_invalid(
            "Expected a non-empty string"
        )

    def test_non_json_condition_value(self):
        self.activity_rules()[0]["conditions"][1][
            "value"
        ] = {"INVALID", "SET"}

        self.assert_invalid(
            "Condition value is not JSON-compatible"
        )

    # ---------------------------------------------------------
    # 7. Direct evaluation and execution mappings
    # ---------------------------------------------------------

    def test_missing_white_mapping(self):
        del self.evaluation_mapping()["WHITE"]

        self.assert_invalid(
            "Source state coverage is incomplete or invalid"
        )

    def test_unrecognized_evaluation_state(self):
        self.evaluation_mapping()["UNKNOWN"] = (
            "PS-EVL-001"
        )

        self.assert_invalid(
            "Source state coverage is incomplete or invalid"
        )

    def test_white_and_black_mapping_swapped(self):
        mapping = self.evaluation_mapping()

        mapping["WHITE"], mapping["BLACK"] = (
            mapping["BLACK"],
            mapping["WHITE"],
        )

        self.assert_invalid(
            "Source value conflicts with dictionary definition"
        )

    def test_duplicate_evaluation_mapping_target(self):
        mapping = self.evaluation_mapping()

        mapping["GRAY"] = mapping["WHITE"]

        self.assert_invalid(
            "Duplicate direct mapping target"
        )

    def test_missing_stop_mapping(self):
        del self.execution_mapping()["STOP"]

        self.assert_invalid(
            "Source state coverage is incomplete or invalid"
        )

    def test_allow_and_deny_mapping_swapped(self):
        mapping = self.execution_mapping()

        mapping["ALLOW"], mapping["DENY"] = (
            mapping["DENY"],
            mapping["ALLOW"],
        )

        self.assert_invalid(
            "Source value conflicts with dictionary definition"
        )

    def test_execution_mapping_to_evaluation_code(self):
        self.execution_mapping()["DENY"] = (
            "PS-EVL-003"
        )

        self.assert_invalid(
            "belongs to a different axis"
        )

    def test_invalid_direct_evaluation_source_field(self):
        self.configuration[
            "mapping_rules"
        ]["evaluation_classification"][
            "source_field"
        ] = "payload.execution_disposition"

        self.assert_invalid(
            "Expected payload.evaluation_state"
        )

    def test_invalid_direct_execution_source_category(self):
        self.configuration[
            "mapping_rules"
        ]["execution_classification"][
            "source_category"
        ] = "EVALUATION"

        self.assert_invalid(
            "Expected EXECUTION"
        )

    # ---------------------------------------------------------
    # 8. Assessment-based classification
    # ---------------------------------------------------------

    def test_missing_assessment_requirements(self):
        del self.activity_rules()[1][
            "assessment_requirements"
        ]

        self.assert_invalid(
            "Expected a list"
        )

    def test_empty_assessment_requirements(self):
        self.activity_rules()[1][
            "assessment_requirements"
        ] = []

        self.assert_invalid(
            "At least one item is required"
        )

    def test_assessment_requirements_on_rule_based_mapping(self):
        self.activity_rules()[0][
            "assessment_requirements"
        ] = ["UNSUPPORTED_REQUIREMENT"]

        self.assert_invalid(
            "Assessment requirements require"
        )

    def test_vigilance_axis_requires_assessment(self):
        self.configuration[
            "mapping_rules"
        ]["vigilance_classification"][
            "method"
        ] = "DIRECT"

        self.assert_invalid(
            "Vigilance mapping requires separate assessment"
        )

    def test_incident_rule_cannot_use_rule_based_method(self):
        incident_rule = self.vigilance_rules()[2]

        incident_rule["method"] = "RULE_BASED"

        self.assert_invalid(
            "Rule method conflicts with axis method"
        )

    def test_incident_rule_requires_assessment_conditions(self):
        self.vigilance_rules()[2][
            "assessment_requirements"
        ] = []

        self.assert_invalid(
            "At least one item is required"
        )

    def test_invalid_vigilance_classification_unit(self):
        self.configuration[
            "mapping_rules"
        ]["vigilance_classification"][
            "classification_unit"
        ] = "TRANSACTION"

        self.assert_invalid(
            "Vigilance classification must use the event unit"
        )

    # ---------------------------------------------------------
    # 9. DSE compatibility and implementation restrictions
    # ---------------------------------------------------------

    def test_incompatible_data_model_version(self):
        self.configuration[
            "data_model_reference"
        ]["data_model_version"] = "9.9"

        self.assert_invalid(
            "Expected 1.0"
        )

    def test_incompatible_record_schema_identifier(self):
        self.configuration[
            "data_model_reference"
        ]["record_schema_id"] = "UNKNOWN-SCHEMA"

        self.assert_invalid(
            "Expected DSE-SCH-001"
        )

    def test_dictionary_operational_authorization_rejected(self):
        self.dictionary[
            "implementation_scope"
        ]["operational_use_authorized"] = True

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_mapping_operational_authorization_rejected(self):
        self.configuration[
            "implementation_scope"
        ]["operational_use_authorized"] = True

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_external_submission_authorization_rejected(self):
        self.configuration[
            "reporting_separation"
        ]["external_submission_authorized"] = True

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_dictionary_external_reporting_rejected(self):
        self.dictionary[
            "limitations"
        ]["external_reporting_authorized"] = True

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_claim_of_finalized_standard_rejected(self):
        self.dictionary[
            "research_status"
        ]["finalized_standard"] = True

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_claim_of_independent_validation_rejected(self):
        self.configuration[
            "limitations"
        ]["independent_validation_completed"] = True

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_numeric_false_substitute_rejected(self):
        self.configuration[
            "implementation_scope"
        ]["operational_use_authorized"] = 0

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    def test_missing_operational_restriction_rejected(self):
        del self.configuration[
            "implementation_scope"
        ]["operational_use_authorized"]

        self.assert_invalid(
            "Expected explicit boolean false"
        )

    # ---------------------------------------------------------
    # 10. Dictionary extension and replacement
    # ---------------------------------------------------------

    def test_additional_dictionary_code_is_supported(self):
        codes = self.dictionary_axis(
            "risk_classification"
        )["codes"]

        new_code = deepcopy(codes[0])

        new_code["code"] = "PS-RSK-999"
        new_code["name"] = "Additional Sample Risk"

        codes.append(new_code)

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
            result["errors"],
        )

        self.assertEqual(
            result["dictionary_code_count"],
            29,
        )

        self.assertIn(
            "PS-RSK-999",
            result["unmapped_dictionary_codes"],
        )

    def test_additional_code_can_be_mapped(self):
        codes = self.dictionary_axis(
            "risk_classification"
        )["codes"]

        new_code = deepcopy(codes[0])

        new_code["code"] = "PS-RSK-999"
        new_code["name"] = "Additional Sample Risk"

        codes.append(new_code)

        rule = deepcopy(self.risk_rules()[0])

        rule["rule_id"] = "MAP-RSK-999"
        rule["target_code"] = "PS-RSK-999"

        self.risk_rules().append(rule)

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
            result["errors"],
        )

        self.assertEqual(
            result["dictionary_code_count"],
            29,
        )

        self.assertEqual(
            result["referenced_dictionary_code_count"],
            29,
        )

        self.assertNotIn(
            "PS-RSK-999",
            result["unmapped_dictionary_codes"],
        )

    def test_consistent_dictionary_version_update(self):
        self.dictionary["version"] = "0.2"

        self.configuration[
            "dictionary_reference"
        ]["dictionary_version"] = "0.2"

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
            result["errors"],
        )

        self.assertEqual(
            result["dictionary_version"],
            "0.2",
        )


if __name__ == "__main__":
    unittest.main()
