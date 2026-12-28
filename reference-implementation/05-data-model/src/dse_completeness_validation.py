"""Assess DSE completeness without modifying evidence or granting authority."""

import json
from collections import defaultdict
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from dse_record import timestamp
from dse_reference_validation import validate_dse_references
from validate_evidence_configuration import (
    load_evidence_configuration,
    validate_evidence_configuration,
)


ARCHITECTURE = Path(__file__).resolve().parents[1] / "architecture"
MISSING = object()


def same(left, right):
    if left is MISSING or right is MISSING:
        return False
    return json.dumps(left, sort_keys=True) == json.dumps(
        right, sort_keys=True
    )


def matches(payload, conditions):
    return isinstance(payload, dict) and all(
        same(payload.get(key, MISSING), value)
        for key, value in conditions.items()
    )


def read_path(value, path):
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return MISSING
        value = value[key]
    return value


def schema_errors(transaction):
    record_path = ARCHITECTURE / "02-dse-record-schema.json"
    transaction_path = ARCHITECTURE / "03-dse-transaction-schema.json"
    record_schema = json.loads(record_path.read_text(encoding="utf-8"))
    schema = json.loads(transaction_path.read_text(encoding="utf-8"))

    Draft202012Validator.check_schema(record_schema)
    Draft202012Validator.check_schema(schema)

    schema["$id"] = transaction_path.as_uri()
    registry = Registry().with_resource(
        record_path.as_uri(), Resource.from_contents(record_schema)
    )
    validator = Draft202012Validator(
        schema, registry=registry, format_checker=FormatChecker()
    )
    return list(validator.iter_errors(transaction))


def validate_dse_completeness(
    transaction,
    configuration=None,
    related_transactions=None,
    *,
    scenario="PROJECT_SAKURA",
    assessment_stage="POST_EXECUTION_BOUNDARY",
):
    issues = []
    config = None

    def issue(description, category=None, record=None,
              gap_type="INVALID_RECORD", status="INCOMPLETE",
              expected_record_id=None):
        issues.append({
            "status": status,
            "gap_type": gap_type,
            "evidence_category": category,
            "record_id": record.get("record_id") if record else None,
            "expected_record_id": expected_record_id,
            "description": description,
        })

    def finish():
        statuses = {item["status"] for item in issues}
        state = next(
            (s for s in ("INCOMPLETE", "UNDETERMINED")
             if s in statuses),
            "COMPLETE",
        )
        return {
            "transaction_id": (
                transaction.get("transaction_id")
                if isinstance(transaction, dict) else None
            ),
            "validation_type": "DSE_COMPLETENESS",
            "completeness_status": state,
            "checked_at": timestamp(),
            "validation_configuration_id": (
                config.get("configuration_id") if config else None
            ),
            "validation_configuration_version": (
                config.get("configuration_version") if config else None
            ),
            "scenario": scenario,
            "assessment_stage": assessment_stage,
            "issue_count": len(issues),
            "issues": issues,
            "independent_intake_coverage_assessed": False,
            "cryptographic_integrity_assessed": False,
            "substantive_correctness_assessed": False,
            "execution_authorized": False,
            "operational_use_authorized": False,
            "implementation_environment": "REFERENCE_IMPLEMENTATION",
        }

    try:
        config = (
            load_evidence_configuration()
            if configuration is None else configuration
        )
        if not isinstance(config, dict):
            raise ValueError("Configuration must be a mapping.")
        check = validate_evidence_configuration(config)
        if check["validation_status"] != "VALID":
            issue("Evidence validation configuration is invalid.",
                  gap_type="OTHER", status="UNDETERMINED")
            return finish()
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
        config = None
        issue("Evidence validation configuration is unavailable.",
              gap_type="OTHER", status="UNDETERMINED")
        return finish()

    try:
        errors = schema_errors(transaction)
    except Exception as error:
        issue(f"Schema validation unavailable: {type(error).__name__}.",
              gap_type="OTHER", status="UNDETERMINED")
        return finish()

    if errors:
        for error in errors:
            path = "/".join(map(str, error.absolute_path))
            issue(f"Schema violation at {path or '/'}: {error.validator}.")
        return finish()

    reference_result = validate_dse_references(
        transaction, related_transactions
    )

    for item in reference_result["issues"]:
        issue(
            f'{item["issue_code"]}: {item["description"]}',
            record={"record_id": item["record_id"]},
            gap_type="UNRESOLVED_REFERENCE",
            status=("UNDETERMINED"
                    if item["status"] == "UNDETERMINED" else "INCOMPLETE"),
            expected_record_id=item["referenced_record_id"],
        )

    records = transaction["records"]
    groups = defaultdict(list)
    for record in records:
        groups[record["evidence_category"]].append(record)

    def unique(category):
        items = groups[category]
        if len(items) == 1:
            return items[0]
        issue(f"Expected exactly one {category} record.", category,
              gap_type="MISSING_REQUIRED_RECORD" if not items
              else "INVALID_RECORD")
        return None

    for gap in transaction["evidence_gaps"]:
        if gap["gap_status"] == "OPEN":
            issue(f'Existing open gap: {gap["gap_id"]}.',
                  gap["evidence_category"], gap_type=gap["gap_type"],
                  status="UNDETERMINED",
                  expected_record_id=gap["expected_record_id"])

    scope = config["validation_scope"]
    requests = [
        record for record in groups["CONTENT"]
        if any(ref["source_type"] == "USER_REQUEST"
               for ref in record["source_references"])
    ]
    execution = unique("EXECUTION")

    if (
        scenario != scope["supported_scenario"]
        or assessment_stage not in scope["supported_assessment_stage"]
        or (execution and execution["payload"].get("execution_mode")
            != scope["supported_execution_mode"])
        or (len(requests) == 1 and requests[0]["payload"].get("activity")
            != scope["supported_activity"])
    ):
        issue("Assessment scope is unsupported or unverified.",
              gap_type="OTHER", status="UNDETERMINED")
        return finish()

    if len(requests) != 1:
        issue("Expected exactly one original request record.", "CONTENT",
              gap_type="MISSING_REQUIRED_RECORD" if not requests
              else "INVALID_RECORD")
    elif requests[0]["payload"].get("transaction_id") != transaction["transaction_id"]:
        issue("Original request transaction mismatch.", "CONTENT", requests[0],
              gap_type="TRANSACTION_IDENTIFIER_MISMATCH")

    # Required categories and payload fields.

    for rule in config["common_evidence_requirements"]:
        category = rule["evidence_category"]
        if len(groups[category]) < rule["minimum_records"]:
            issue(f'{rule["requirement_id"]}: Insufficient records.',
                  category, gap_type="MISSING_REQUIRED_RECORD")

    for category, fields in config["required_payload_fields"].items():
        for record in groups[category]:
            payload = record["payload"]
            for field in fields:
                if field not in payload:
                    issue(f"Required payload field missing: {field}.",
                          category, record, "MISSING_REQUIRED_FIELD")
            if category != "PROCESS" and not same(
                payload.get("transaction_id", MISSING),
                transaction["transaction_id"],
            ):
                issue("Payload transaction mismatch.", category, record,
                      "TRANSACTION_IDENTIFIER_MISMATCH")

    # Preserve module outputs and reconcile every expected native record.

    processes = {}
    for stage in config["required_process_stages"]:
        candidates = [r for r in groups["PROCESS"]
                      if r["payload"].get("process_stage") == stage]
        if len(candidates) != 1:
            issue(f"Expected exactly one process for {stage}.", "PROCESS",
                  gap_type="MISSING_REQUIRED_RECORD" if not candidates
                  else "INVALID_RECORD")
            continue
        output = candidates[0]["payload"].get("module_output")
        if not isinstance(output, dict) or output.get(
            "transaction_id"
        ) != transaction["transaction_id"]:
            issue(f"Invalid process output: {stage}.",
                  "PROCESS", candidates[0])
            continue
        processes[stage] = output

    policy = unique("POLICY")
    if policy and "POLICY_BINDING" in processes and not same(
        policy["payload"], processes["POLICY_BINDING"]
    ):
        issue("Policy record differs from Policy Binding output.",
              "POLICY", policy)

    for name, rule in config["expected_record_coverage"].items():
        category = rule["target_evidence_category"]
        field = rule["native_identifier_field"]
        stage = rule["source_process_stage"]
        if stage not in processes:
            continue
        source = read_path(processes[stage], rule["source_path"])
        items = source if isinstance(source, list) else [source]
        expected = {}

        for item in items:
            identifier = item.get(field) if isinstance(item, dict) else None
            if not isinstance(identifier, str) or not identifier.strip():
                issue(f"{name}: Missing or invalid source identifier.", category,
                      gap_type="MISSING_REQUIRED_FIELD")
            elif identifier in expected:
                issue(f"{name}: Duplicate source identifier {identifier}.",
                      category, gap_type="DUPLICATE_RECORD_IDENTIFIER")
            else:
                expected[identifier] = item

        actual = defaultdict(list)
        for record in groups[category]:
            identifier = record["payload"].get(field)
            if not isinstance(identifier, str) or not identifier.strip():
                issue(f"{name}: Invalid native identifier.", category, record)
                continue
            actual[identifier].append(record)

        for identifier, item in expected.items():
            candidates = actual[identifier]
            if len(candidates) != 1:
                issue(f"{name}: Expected one record for {identifier}.", category,
                      gap_type="MISSING_REQUIRED_RECORD" if not candidates
                      else "DUPLICATE_RECORD_IDENTIFIER")
            elif not same(candidates[0]["payload"], item):
                issue(f"{name}: Original payload mismatch for {identifier}.",
                      category, candidates[0])

        for identifier in actual.keys() - expected.keys():
            issue(f"{name}: Unexpected record {identifier}.", category)

    # Acquired document content must also be preserved as evidence.

    for rule in config["conditional_content_requirements"]:
        for source in groups[rule["source_evidence_category"]]:
            payload = source["payload"]
            if not matches(payload, rule["source_conditions"]):
                continue
            category = rule["required_evidence_category"]
            candidates = [
                record for record in groups[category]
                if same(record["payload"].get(rule["target_identifier_field"], MISSING),
                        payload.get(rule["source_identifier_field"], MISSING))
                and all(same(record["payload"].get(field, MISSING),
                             payload.get(field, MISSING))
                        for field in rule["required_matching_payload_fields"])
                and any(ref["record_id"] == source["record_id"]
                        and ref["relationship"] == rule["required_reference_relationship"]
                        for ref in record["record_references"])
            ]
            if len(candidates) < rule["minimum_matching_records"]:
                issue(f'{rule["requirement_id"]}: Matching content evidence missing.',
                      category, source, "MISSING_REQUIRED_RECORD")

    # Lifecycle-specific requirements and cross-record consistency.

    outcome = unique("OUTCOME")

    def check_fields(record, requirements):
        payload = record["payload"]
        category = record["evidence_category"]
        for field in requirements.get("non_null_fields", []):
            if payload.get(field) is None:
                issue(f"Lifecycle requires non-null {field}.", category,
                      record, "MISSING_REQUIRED_FIELD")
        for field in requirements.get("null_fields", []):
            if field not in payload or payload[field] is not None:
                issue(f"Lifecycle requires explicit null {field}.", category, record)
        for key, minimum in (("minimum_collection_sizes", True),
                             ("maximum_collection_sizes", False)):
            for field, limit in requirements.get(key, {}).items():
                collection = payload.get(field)
                if not isinstance(collection, list) or (
                    len(collection) < limit if minimum else len(collection) > limit
                ):
                    issue(f"Lifecycle collection requirement failed: {field}.",
                          category, record)
        event = requirements.get("required_runtime_event")
        if event is not None and not any(
            matches(item, event) for item in (
                payload["runtime_results"]
                if isinstance(payload.get("runtime_results"), list) else []
            )
        ):
            issue("Required runtime event is missing.", category, record,
                  "MISSING_REQUIRED_RECORD")

    if execution and outcome:
        lifecycle = [rule for rule in config["lifecycle_evidence_requirements"]
                     if matches(execution["payload"], rule["conditions"])]
        if len(lifecycle) != 1:
            issue("Lifecycle state is not covered by this configuration.",
                  "EXECUTION", execution, "OTHER", "UNDETERMINED")
        else:
            rule = lifecycle[0]
            if transaction["transaction_status"] != rule["expected_transaction_status"]:
                issue("Transaction status differs from lifecycle requirement.",
                      "EXECUTION", execution)
            check_fields(execution, rule["required_execution_evidence"])
            check_fields(outcome, rule["required_outcome_evidence"])
            if "expected_human_intervention_required" in rule and not same(
                execution["payload"].get("human_intervention_required", MISSING),
                rule["expected_human_intervention_required"],
            ):
                issue("Human intervention condition differs from lifecycle requirement.",
                      "EXECUTION", execution)

    for rule in config["cross_record_consistency"]:
        source = groups[rule["source_evidence_category"]]
        target = groups[rule["target_evidence_category"]]
        if len(source) != 1 or len(target) != 1:
            continue
        if not same(source[0]["payload"].get(rule["source_field"], MISSING),
                    target[0]["payload"].get(rule["target_field"], MISSING)):
            issue(f'{rule["consistency_id"]}: Cross-record mismatch.',
                  target[0]["evidence_category"], target[0])

    return finish()
