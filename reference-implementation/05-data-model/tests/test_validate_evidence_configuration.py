import sys
import tempfile
import unittest

from copy import deepcopy
from pathlib import Path

import yaml


BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "src"))

from validate_evidence_configuration import (
    DEFAULT_CONFIGURATION_PATH,
    load_evidence_configuration,
    validate_evidence_configuration,
)


class EvidenceConfigurationValidationTests(
    unittest.TestCase
):

    def setUp(self):

        self.configuration = (
            load_evidence_configuration()
        )

    def validate(self):

        return validate_evidence_configuration(
            self.configuration
        )

    def assert_invalid(self, expected_path=None):

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "INVALID",
        )

        self.assertGreater(
            result["error_count"],
            0,
        )

        self.assertEqual(
            result["error_count"],
            len(result["errors"]),
        )

        if expected_path is not None:

            self.assertTrue(
                any(
                    error["configuration_path"]
                    .startswith(expected_path)
                    for error in result["errors"]
                ),
                result["errors"],
            )

        return result

    def load_temporary_yaml(self, content):

        with tempfile.TemporaryDirectory() as directory:

            path = (
                Path(directory)
                / "configuration.yaml"
            )

            path.write_text(
                content,
                encoding="utf-8",
            )

            return load_evidence_configuration(
                path
            )

    # 1. Configuration loading

    def test_default_configuration_exists(self):

        self.assertTrue(
            DEFAULT_CONFIGURATION_PATH.is_file()
        )

    def test_valid_configuration(self):

        result = self.validate()

        self.assertEqual(
            result["validation_status"],
            "VALID",
            result["errors"],
        )

        self.assertEqual(
            result["error_count"],
            0,
        )

        self.assertEqual(
            result["errors"],
            [],
        )

    def test_explicit_configuration_path(self):

        loaded = load_evidence_configuration(
            DEFAULT_CONFIGURATION_PATH
        )

        self.assertEqual(
            loaded,
            self.configuration,
        )

    def test_duplicate_yaml_key(self):

        with self.assertRaises(ValueError):

            self.load_temporary_yaml(
                "configuration_id: FIRST\n"
                "configuration_id: SECOND\n"
            )

    def test_duplicate_nested_yaml_key(self):

        with self.assertRaises(ValueError):

            self.load_temporary_yaml(
                "validation:\n"
                "  required: true\n"
                "  required: false\n"
            )

    def test_non_mapping_yaml(self):

        with self.assertRaises(ValueError):

            self.load_temporary_yaml(
                "- first\n"
                "- second\n"
            )

    def test_unsafe_yaml_tag(self):

        with self.assertRaises(yaml.YAMLError):

            self.load_temporary_yaml(
                "value: !!python/object:builtins.object {}\n"
            )

    # 2. Identity and compatibility

    def test_invalid_configuration_identifier(self):

        self.configuration[
            "configuration_id"
        ] = "UNKNOWN"

        self.assert_invalid(
            "configuration_id"
        )

    def test_unsupported_configuration_version(self):

        self.configuration[
            "configuration_version"
        ] = "2.0"

        self.assert_invalid(
            "configuration_version"
        )

    def test_invalid_configuration_status(self):

        self.configuration[
            "configuration_status"
        ] = "APPROVED"

        self.assert_invalid(
            "configuration_status"
        )

    def test_data_model_version_mismatch(self):

        self.configuration[
            "data_model_reference"
        ]["data_model_version"] = "2.0"

        self.assert_invalid(
            "data_model_reference"
        )

    def test_schema_version_mismatch(self):

        self.configuration[
            "schema_references"
        ]["transaction_schema_version"] = "2.0"

        self.assert_invalid(
            "schema_references"
        )

    # 3. Principles and validation scope

    def test_missing_validation_principle(self):

        del self.configuration[
            "validation_principles"
        ]["preserve_original_evidence"]

        self.assert_invalid(
            "validation_principles"
        )

    def test_weakened_validation_principle(self):

        self.configuration[
            "validation_principles"
        ]["prohibit_fabricated_evidence"] = False

        self.assert_invalid(
            "validation_principles"
        )

    def test_unsupported_activity(self):

        self.configuration[
            "validation_scope"
        ]["supported_activity"] = "UNKNOWN"

        self.assert_invalid(
            "validation_scope"
        )

    def test_unsupported_execution_mode(self):

        self.configuration[
            "validation_scope"
        ]["supported_execution_mode"] = "LIVE"

        self.assert_invalid(
            "validation_scope"
        )

    def test_disabled_schema_validation(self):

        self.configuration[
            "validation_dimensions"
        ]["schema_validation"]["required"] = False

        self.assert_invalid(
            "validation_dimensions"
        )

    def test_disabled_reference_validation(self):

        self.configuration[
            "validation_dimensions"
        ]["reference_integrity"]["required"] = False

        self.assert_invalid(
            "validation_dimensions"
        )

    # 4. Completeness statuses

    def test_missing_completeness_status(self):

        del self.configuration[
            "completeness_statuses"
        ]["UNDETERMINED"]

        self.assert_invalid(
            "completeness_statuses"
        )

    def test_invalid_status_precedence(self):

        self.configuration[
            "status_precedence"
        ] = [
            "COMPLETE",
            "INCOMPLETE",
            "UNDETERMINED",
        ]

        self.assert_invalid(
            "status_precedence"
        )

    def test_invalid_reference_result_mapping(self):

        self.configuration[
            "validation_result_mapping"
        ]["reference_integrity"][
            "INVALID"
        ] = "CONTINUE"

        self.assert_invalid(
            "validation_result_mapping"
        )

    # 5. Common evidence requirements

    def test_missing_evidence_category(self):

        self.configuration[
            "common_evidence_requirements"
        ].pop()

        self.assert_invalid(
            "common_evidence_requirements"
        )

    def test_duplicate_evidence_category(self):

        requirements = self.configuration[
            "common_evidence_requirements"
        ]

        duplicate = deepcopy(
            requirements[0]
        )

        duplicate["requirement_id"] = (
            "DSE-REQ-TEST-DUPLICATE"
        )

        requirements.append(duplicate)

        self.assert_invalid(
            "common_evidence_requirements"
        )

    def test_duplicate_requirement_identifier(self):

        requirements = self.configuration[
            "common_evidence_requirements"
        ]

        requirements[1]["requirement_id"] = (
            requirements[0]["requirement_id"]
        )

        self.assert_invalid(
            "common_evidence_requirements"
        )

    def test_reduced_minimum_record_count(self):

        for requirement in self.configuration[
            "common_evidence_requirements"
        ]:

            if requirement[
                "evidence_category"
            ] == "PROCESS":

                requirement[
                    "minimum_records"
                ] = 1

        self.assert_invalid(
            "common_evidence_requirements"
        )

    def test_boolean_record_count_rejected(self):

        self.configuration[
            "common_evidence_requirements"
        ][0]["minimum_records"] = True

        self.assert_invalid(
            "common_evidence_requirements"
        )

    def test_missing_process_stage(self):

        self.configuration[
            "required_process_stages"
        ].remove("MACHINE_VIGILANCE")

        self.assert_invalid(
            "required_process_stages"
        )

    # 6. Expected record coverage

    def test_missing_record_coverage_rule(self):

        del self.configuration[
            "expected_record_coverage"
        ]["fact_records"]

        self.assert_invalid(
            "expected_record_coverage"
        )

    def test_invalid_source_path(self):

        self.configuration[
            "expected_record_coverage"
        ]["fact_records"]["source_path"] = [
            "unknown",
            "facts",
        ]

        self.assert_invalid(
            "expected_record_coverage"
        )

    def test_disabled_payload_preservation(self):

        self.configuration[
            "expected_record_coverage"
        ]["evaluation_records"][
            "preserve_original_payload"
        ] = False

        self.assert_invalid(
            "expected_record_coverage"
        )

    def test_disabled_unique_record_requirement(self):

        self.configuration[
            "expected_record_coverage"
        ]["fact_records"][
            "require_exactly_one_record_per_source_item"
        ] = False

        self.assert_invalid(
            "expected_record_coverage"
        )

    # 7. Conditional content and required fields

    def test_missing_conditional_content_rule(self):

        self.configuration[
            "conditional_content_requirements"
        ] = []

        self.assert_invalid(
            "conditional_content_requirements"
        )

    def test_invalid_content_reference_relationship(self):

        self.configuration[
            "conditional_content_requirements"
        ][0][
            "required_reference_relationship"
        ] = "RELATED_TO"

        self.assert_invalid(
            "conditional_content_requirements"
        )

    def test_missing_required_payload_field(self):

        self.configuration[
            "required_payload_fields"
        ]["EXECUTION"].remove(
            "execution_status"
        )

        self.assert_invalid(
            "required_payload_fields"
        )

    def test_duplicate_required_payload_field(self):

        self.configuration[
            "required_payload_fields"
        ]["FACT"].append("fact_id")

        self.assert_invalid(
            "required_payload_fields"
        )

    def test_disabled_lifecycle_field_validation(self):

        self.configuration[
            "field_validation_rules"
        ][
            "require_lifecycle_specific_value_validation"
        ] = False

        self.assert_invalid(
            "field_validation_rules"
        )

    # 8. Lifecycle requirements

    def lifecycle_rule(
        self,
        disposition,
        execution_status,
    ):

        for rule in self.configuration[
            "lifecycle_evidence_requirements"
        ]:

            if rule["conditions"] == {
                "execution_disposition": disposition,
                "execution_status": execution_status,
            }:

                return rule

        self.fail(
            "Required lifecycle rule not found."
        )

    def test_missing_lifecycle_rule(self):

        self.configuration[
            "lifecycle_evidence_requirements"
        ].pop()

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_duplicate_lifecycle_conditions(self):

        rules = self.configuration[
            "lifecycle_evidence_requirements"
        ]

        duplicate = deepcopy(rules[0])

        duplicate["requirement_id"] = (
            "DSE-LC-TEST-DUPLICATE"
        )

        duplicate["lifecycle_name"] = (
            "TEST_DUPLICATE"
        )

        rules.append(duplicate)

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_invalid_hold_transaction_status(self):

        rule = self.lifecycle_rule(
            "HOLD",
            "NOT_STARTED",
        )

        rule[
            "expected_transaction_status"
        ] = "CLOSED"

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_missing_execution_completion_evidence(self):

        rule = self.lifecycle_rule(
            "ALLOW",
            "COMPLETED",
        )

        rule[
            "required_execution_evidence"
        ]["non_null_fields"].remove(
            "ended_at"
        )

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_reduced_runtime_evidence_requirement(self):

        rule = self.lifecycle_rule(
            "ALLOW",
            "COMPLETED",
        )

        rule[
            "required_execution_evidence"
        ]["minimum_collection_sizes"][
            "runtime_results"
        ] = 0

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_invalid_denied_execution_steps(self):

        rule = self.lifecycle_rule(
            "DENY",
            "NOT_STARTED",
        )

        rule[
            "required_execution_evidence"
        ]["maximum_collection_sizes"][
            "step_results"
        ] = 1

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_missing_safe_state_confirmation(self):

        rule = self.lifecycle_rule(
            "STOP",
            "SAFE_STATE",
        )

        del rule[
            "required_execution_evidence"
        ]["required_runtime_event"][
            "safe_state_confirmed"
        ]

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_disabled_human_intervention(self):

        rule = self.lifecycle_rule(
            "STOP",
            "STOP_UNCONFIRMED",
        )

        rule[
            "expected_human_intervention_required"
        ] = False

        self.assert_invalid(
            "lifecycle_evidence_requirements"
        )

    def test_invalid_unrecognized_lifecycle_status(self):

        self.configuration[
            "unrecognized_lifecycle_status"
        ] = "COMPLETE"

        self.assert_invalid(
            "unrecognized_lifecycle_status"
        )

    # 9. Cross-record consistency

    def test_missing_consistency_rule(self):

        self.configuration[
            "cross_record_consistency"
        ].pop()

        self.assert_invalid(
            "cross_record_consistency"
        )

    def test_duplicate_consistency_rule(self):

        rules = self.configuration[
            "cross_record_consistency"
        ]

        duplicate = deepcopy(rules[0])

        duplicate["consistency_id"] = (
            "DSE-CON-TEST-DUPLICATE"
        )

        rules.append(duplicate)

        self.assert_invalid(
            "cross_record_consistency"
        )

    def test_invalid_consistency_comparison(self):

        self.configuration[
            "cross_record_consistency"
        ][0]["comparison"] = "IGNORE"

        self.assert_invalid(
            "cross_record_consistency"
        )

    # 10. Evidence gap management

    def test_disabled_gap_preservation(self):

        self.configuration[
            "evidence_gap_management"
        ]["preserve_detected_gaps"] = False

        self.assert_invalid(
            "evidence_gap_management"
        )

    def test_disabled_resolution_evidence(self):

        self.configuration[
            "evidence_gap_management"
        ]["require_resolution_evidence"] = False

        self.assert_invalid(
            "evidence_gap_management"
        )

    def test_open_gap_allowed_as_complete(self):

        self.configuration[
            "evidence_gap_management"
        ][
            "unresolved_gap_prevents_complete_status"
        ] = False

        self.assert_invalid(
            "evidence_gap_management"
        )

    def test_missing_gap_type(self):

        self.configuration[
            "evidence_gap_management"
        ]["permitted_gap_types"].remove(
            "UNRESOLVED_REFERENCE"
        )

        self.assert_invalid(
            "evidence_gap_management"
        )

    # 11. Assessment recording

    def test_disabled_assessment_timestamp(self):

        self.configuration[
            "assessment_recording"
        ]["record_assessment_timestamp"] = False

        self.assert_invalid(
            "assessment_recording"
        )

    def test_disabled_gap_history(self):

        self.configuration[
            "assessment_recording"
        ]["preserve_evidence_gap_history"] = False

        self.assert_invalid(
            "assessment_recording"
        )

    # 12. Implementation restrictions

    def test_operational_authorization_rejected(self):

        self.configuration[
            "operational_use_authorized"
        ] = True

        self.assert_invalid(
            "operational_use_authorized"
        )

    def test_external_action_rejected(self):

        self.configuration[
            "implementation_restrictions"
        ]["external_action_permitted"] = True

        self.assert_invalid(
            "implementation_restrictions"
        )

    def test_false_independent_validation_claim(self):

        self.configuration[
            "implementation_restrictions"
        ]["independent_validation_completed"] = True

        self.assert_invalid(
            "implementation_restrictions"
        )

    def test_false_approval_claim(self):

        self.configuration[
            "implementation_restrictions"
        ]["configuration_approval_completed"] = True

        self.assert_invalid(
            "implementation_restrictions"
        )

    # 13. Validation robustness and independence

    def test_invalid_configuration_structure(self):

        result = validate_evidence_configuration(
            None
        )

        self.assertEqual(
            result["validation_status"],
            "INVALID",
        )

    def test_invalid_nested_structure(self):

        self.configuration[
            "validation_principles"
        ] = []

        self.assert_invalid(
            "validation_principles"
        )

    def test_validation_does_not_modify_configuration(self):

        original = deepcopy(
            self.configuration
        )

        self.validate()

        self.assertEqual(
            self.configuration,
            original,
        )

    def test_validation_result_restrictions(self):

        result = self.validate()

        for field in (
            "independent_validation_completed",
            "configuration_approval_completed",
            "evidence_completeness_assessed",
            "execution_authorized",
            "operational_use_authorized",
        ):

            self.assertIs(
                result[field],
                False,
            )

        self.assertEqual(
            result["implementation_environment"],
            "REFERENCE_IMPLEMENTATION",
        )

        self.assertEqual(
            result["validation_type"],
            "DSE_EVIDENCE_CONFIGURATION_VALIDATION",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
