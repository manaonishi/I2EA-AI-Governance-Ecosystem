
"""Map DSE evidence to provisional AIDOA codes, without granting authority."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from validate_aidoa_configuration import (
    load_aidoa_dictionary,
    load_mapping_configuration,
    validate_aidoa_configuration,
    timestamp,
)

sys.path.insert(0, str(
    Path(__file__).resolve().parents[2] / "05-data-model" / "src"
))

from dse_reference_validation import validate_dse_references
from dse_completeness_validation import schema_errors


MISSING = object()
MAPPED = "MAPPED"
UNMAPPED = "UNMAPPED"
UNKNOWN = "UNDETERMINED"


def read_field(record, path):
    value = record
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return MISSING
        value = value[part]
    return value


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def same(left, right):
    return type(left) is type(right) and left == right


def condition_status(record, condition):
    value = read_field(record, condition["field"])
    operator = condition["operator"]

    if value is MISSING:
        return UNKNOWN

    if operator == "EXISTS":
        return MAPPED

    if operator == "NOT_NULL":
        return UNMAPPED if value is None else MAPPED

    if operator == "EQUALS":
        return MAPPED if same(value, condition["value"]) else UNMAPPED

    if operator == "IN":
        return MAPPED if any(
            same(value, item) for item in condition["values"]
        ) else UNMAPPED

    return UNKNOWN


def combine(states):
    if UNKNOWN in states:
        return UNKNOWN
    if UNMAPPED in states:
        return UNMAPPED
    return MAPPED if states else UNKNOWN


def source_status(record, required_type):
    sources = record.get("source_references")
    if not isinstance(sources, list) or not sources:
        return UNKNOWN
    if any(
        not isinstance(source, dict)
        or not identifier(source.get("source_type"))
        for source in sources
    ):
        return UNKNOWN
    return MAPPED if any(
        source["source_type"] == required_type for source in sources
    ) else UNMAPPED


def activity_occurrence(rule_id, record):
    fields = {
        "CONTENT": "transaction_id",
        "FACT": "fact_id",
        "EVALUATION": "evaluation_id",
        "AUTHORITY": "authority_record_id",
        "EXECUTION": "execution_id",
        "OUTCOME": "outcome_id",
    }
    field = fields.get(record.get("evidence_category"))
    native_id = read_field(record, "payload." + field) if field else MISSING
    if not identifier(native_id):
        return None
    return f"{rule_id}:{native_id}"


def valid_timestamp(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).utcoffset() is not None
    except (AttributeError, TypeError, ValueError):
        return False


def map_dse_transaction(
    transaction,
    dictionary=None,
    configuration=None,
    assessments=None,
    related_transactions=None,
    persistence_validation=None,
):
    """Return classifications and unresolved candidates.

    Assessment records require assessment_id, transaction_id,
    mapping_rule_id, assessed_at, assessment_criteria_id,
    assessment_criteria_version, assessment_source, rationale,
    evidence_record_references (DSE record IDs), and
    requirement_states (requirement name -> recorded state).
    Activity assessments require target_record_id;
    vigilance assessments require event_id.
    Assessments are supplied evidence, not verified authority.
    """
    if dictionary is None:
        dictionary = load_aidoa_dictionary()
    if configuration is None:
        configuration = load_mapping_configuration()

    validation = validate_aidoa_configuration(dictionary, configuration)
    if validation["validation_status"] != "VALID":
        raise ValueError("Invalid AIDOA configuration: " + json.dumps(
            validation["errors"]
        ))

    if not isinstance(transaction, dict) or not identifier(
        transaction.get("transaction_id")
    ):
        raise ValueError("A DSE transaction identifier is required.")

    records = transaction.get("records")
    if not isinstance(records, list):
        raise ValueError("DSE records must be a list.")

    transaction_id = transaction["transaction_id"]
    mapped_at = timestamp()
    rules = configuration["mapping_rules"]
    axes = dictionary["classification_axes"]
    mappings = []
    limitations = [
        "Provisional Project Sakura classification only.",
        "Recorded states do not establish substantive correctness.",
        "Assessment source authority and criteria validity are not verified.",
    ]

    completeness = transaction.get("evidence_completeness")
    if not isinstance(completeness, dict) or completeness.get("status") != "COMPLETE":
        limitations.append("Evidence completeness is not established.")

    schema_findings = [
        {"path": list(error.absolute_path), "message": error.message}
        for error in schema_errors(transaction)
    ]
    reference_validation = validate_dse_references(
        transaction, related_transactions
    )
    integrity_block = bool(schema_findings) or (
        reference_validation["validation_status"] != "VALID"
    )
    if persistence_validation is None:
        limitations.append("Persistence integrity not assessed.")
    else:
        limitations.append("Supplied persistence result is not independently authenticated.")
        if (
            not isinstance(persistence_validation, dict)
            or persistence_validation.get("integrity_status") != "VALID"
        ):
            integrity_block = True

    index = {
        record["record_id"]: record
        for record in records
        if isinstance(record, dict)
        and identifier(record.get("record_id"))
    }
    superseded = {
        record["supersedes_record_id"]
        for record in index.values()
        if identifier(record.get("supersedes_record_id"))
    }
    current = [
        record for key, record in index.items()
        if key not in superseded
    ]
    groups = defaultdict(list)
    for record in current:
        category = record.get("evidence_category")
        if identifier(category):
            groups[category].append(record)

    requests = [
        record for record in groups["CONTENT"]
        if source_status(record, "USER_REQUEST") == MAPPED
    ]
    activity = (
        read_field(requests[0], "payload.activity")
        if len(requests) == 1 else MISSING
    )
    if not identifier(activity):
        activity = MISSING
        limitations.append("Original transaction activity is not uniquely established.")

    if assessments is None:
        assessments = []
    if not isinstance(assessments, list) or not all(
        isinstance(item, dict) for item in assessments
    ):
        raise ValueError("Assessments must be a list of objects.")

    assessment_rules = {
        rule["rule_id"]
        for rule in (
            rules["activity_classification"]
            + rules["risk_classification"]["rules"]
            + rules["vigilance_classification"]["rules"]
        )
        if rule.get("assessment_requirements")
    }
    if any(
        item.get("mapping_rule_id") not in assessment_rules
        or item.get("transaction_id") != transaction_id
        for item in assessments
    ):
        raise ValueError("Unknown assessment rule or transaction mismatch.")

    assessment_ids = Counter(
        item["assessment_id"] for item in assessments
        if identifier(item.get("assessment_id"))
    )

    def references(rows):
        return sorted({row["record_id"] for row in rows})

    def emit(axis, rule_id, method, code, status, reason, refs,
             unit, occurrence=None, **extra):
        if integrity_block and status != UNKNOWN:
            status = UNKNOWN
            reason = "DSE integrity verification is unresolved or invalid. " + reason

        mappings.append({
            "mapping_id": "MAP-" + uuid4().hex,
            "transaction_id": transaction_id,
            "classification_axis": axes[axis]["axis_id"],
            "classification_code": code if status == MAPPED else None,
            "candidate_code": code,
            "mapping_rule_id": rule_id,
            "mapping_method": method,
            "mapping_status": status,
            "mapping_rationale": reason,
            "classification_unit": unit,
            "occurrence_id": occurrence,
            "evidence_record_references": refs,
            "dictionary_id": dictionary["dictionary_id"],
            "dictionary_version": dictionary["version"],
            "mapping_configuration_id": configuration["configuration_id"],
            "mapping_configuration_version": configuration["version"],
            "mapped_at": mapped_at,
            "implementation_environment": "REFERENCE_IMPLEMENTATION",
            "operational_use_authorized": False,
            **extra,
        })

    def assess(axis, rule, unit, attributes):
        rule_id = rule["rule_id"]
        code = rule["target_code"]
        category = rule.get("source_category")
        candidates = [
            item for item in assessments
            if item["mapping_rule_id"] == rule_id
        ]
        by_target = defaultdict(list)
        target_key = "event_id" if unit == "EVENT" else "target_record_id"

        for item in candidates:
            target = item.get(target_key) if unit != "TRANSACTION" else transaction_id
            by_target[target if identifier(target) else None].append(item)

        if not by_target:
            by_target[None] = []

        for target, items in by_target.items():
            status = UNKNOWN
            reason = "A complete supporting assessment is required."
            refs = []
            assessment_id = None

            if len(items) == 1:
                item = items[0]
                assessment_id = item.get("assessment_id")
                supplied = item.get("evidence_record_references")
                refs = supplied if isinstance(supplied, list) else []
                valid_refs = (
                    bool(refs)
                    and all(identifier(ref) and ref in index
                            and ref not in superseded for ref in refs)
                )
                categories = {
                    index[ref].get("evidence_category")
                    for ref in refs if identifier(ref) and ref in index
                }
                required = set(rule.get("required_evidence_categories", []))
                complete = (
                    identifier(assessment_id)
                    and assessment_ids[assessment_id] == 1
                    and valid_timestamp(item.get("assessed_at"))
                    and all(identifier(item.get(field)) for field in (
                        "assessment_criteria_id", "assessment_criteria_version",
                        "assessment_source", "rationale",
                    ))
                    and valid_refs and required <= categories
                    and identifier(target)
                    and (not category or (
                        target in index and target in refs
                        and index[target].get("evidence_category") == category
                    ))
                )
                states = item.get("requirement_states")
                if complete and isinstance(states, dict):
                    values = [
                        states.get(name) for name in rule["assessment_requirements"]
                    ]
                    if all(value == "CONFIRMED" for value in values):
                        status = MAPPED
                        reason = "Supplied assessment confirms all required conditions."
                    elif (
                        all(value in ("CONFIRMED", "NOT_CONFIRMED")
                            for value in values)
                        and "NOT_CONFIRMED" in values
                    ):
                        status = UNMAPPED
                        reason = "Supplied assessment identifies an unsatisfied condition."

            elif len(items) > 1:
                reason = "Multiple assessments exist for the same classification scope."

            occurrence = target
            if category:
                occurrence = (
                    activity_occurrence(rule_id, index[target])
                    if target in index else None
                )
                if occurrence is None and status == MAPPED:
                    status = UNKNOWN
                    reason = "Native activity occurrence identifier is missing."

            emit(axis, rule_id, "ASSESSMENT_BASED", code, status,
                 reason, refs, unit, occurrence, assessment_id=assessment_id,
                 event_id=target if unit == "EVENT" else None,
                 assessment_records=deepcopy(items), attributes=attributes)

    def activity_condition(rule):
        required = rule.get("required_transaction_activity")
        if required is None:
            return MAPPED
        if activity is MISSING:
            return UNKNOWN
        return MAPPED if same(activity, required) else UNMAPPED

    axis = "activity_classification"
    for rule in rules[axis]:
        if rule["method"] == "ASSESSMENT_BASED":
            assess(axis, rule, "EVIDENCE_RECORD", {})
            continue

        rows = groups[rule["source_category"]]
        if "required_source_type" in rule:
            rows = [
                row for row in rows
                if source_status(row, rule["required_source_type"]) != UNMAPPED
            ]

        for row in rows or [None]:
            if row is None:
                status = UNKNOWN
                refs = []
                occurrence = None
            else:
                states = [
                    condition_status(row, condition)
                    for condition in rule["conditions"]
                ]
                states.append(activity_condition(rule))
                if "required_source_type" in rule:
                    states.append(source_status(row, rule["required_source_type"]))
                    if len(requests) != 1:
                        states.append(UNKNOWN)
                status = combine(states)
                refs = references([row] + (
                    requests if rule.get("required_transaction_activity") else []
                ))
                occurrence = activity_occurrence(rule["rule_id"], row)
                if occurrence is None and status == MAPPED:
                    status = UNKNOWN

            emit(axis, rule["rule_id"], rule["method"], rule["target_code"],
                 status, rule["rationale"], refs, "EVIDENCE_RECORD", occurrence)

    axis = "risk_classification"
    risk = rules[axis]
    for rule in risk["rules"]:
        attributes = deepcopy(risk["default_risk_attributes"])
        if rule["method"] == "ASSESSMENT_BASED":
            assess(axis, rule, "TRANSACTION", attributes)
            continue

        required = rule["required_evidence_categories"]
        rows = [row for category in required for row in groups[category]]
        status = combine([
            activity_condition(rule),
            MAPPED if all(groups[category] for category in required) else UNKNOWN,
        ])
        emit(axis, rule["rule_id"], rule["method"], rule["target_code"],
             status, rule["rationale"], references(rows + requests),
             "TRANSACTION", transaction_id, attributes=attributes)

    for axis in ("evaluation_classification", "execution_classification"):
        spec = rules[axis]
        axis_id = axes[axis]["axis_id"]
        for row in groups[spec["source_category"]] or [None]:
            value = read_field(row, spec["source_field"])
            code = spec["value_mapping"].get(value) if isinstance(value, str) else None
            status = MAPPED if code else UNKNOWN
            reason = "Direct mapping of an explicitly recorded state."
            preserved = {}

            if row is not None:
                for field in spec["preserve_fields"]:
                    original = read_field(row, field)
                    if original is not MISSING:
                        preserved[field] = deepcopy(original)

                if axis == "evaluation_classification":
                    applicability = read_field(row, "payload.applicability_state")
                    evaluation_status = read_field(row, "payload.evaluation_status")
                    if (
                        applicability == "NOT_APPLICABLE"
                        and value is None and evaluation_status == "NOT_EVALUATED"
                    ):
                        status = UNMAPPED
                        reason = "Evaluation was recorded as not applicable."
                    elif not (
                        (applicability == "APPLICABLE" and value in ("WHITE", "BLACK")
                         and evaluation_status == "COMPLETED")
                        or (applicability in ("APPLICABLE", "UNDETERMINED")
                            and value == "GRAY" and evaluation_status == "PENDING_EVIDENCE")
                    ):
                        status = UNKNOWN
                        reason = "Evaluation state or applicability is inconsistent or missing."
                elif read_field(row, "payload.execution_mode") != "SIMULATED":
                    status = UNKNOWN
                    reason = "Execution evidence is outside the simulated scope."
            else:
                reason = "Required evidence record is missing."

            native_field = "evaluation_id" if axis_id == "EVL" else "execution_id"
            occurrence = read_field(row, "payload." + native_field)
            if not identifier(occurrence):
                occurrence = None
                if status == MAPPED:
                    status = UNKNOWN
                    reason = "Native occurrence identifier is missing."

            emit(axis, "DIRECT-" + axis_id + "-" + (
                value if code else "UNRESOLVED"
            ), "DIRECT", code, status, reason,
                 references([row]) if row else [],
                 "EVIDENCE_RECORD", occurrence,
                 preserved_fields=preserved,
                 attributes=deepcopy(spec["default_attributes"]))

    axis = "vigilance_classification"
    for rule in rules[axis]["rules"]:
        assess(axis, rule, "EVENT", deepcopy(
            rules[axis]["default_event_attributes"]
        ))

    return {
        "transaction_id": transaction_id,
        "parent_transaction_id": transaction.get("parent_transaction_id"),
        "transaction_activity": None if activity is MISSING else activity,
        "dictionary_id": dictionary["dictionary_id"],
        "dictionary_version": dictionary["version"],
        "mapping_configuration_id": configuration["configuration_id"],
        "mapping_configuration_version": configuration["version"],
        "mapped_at": mapped_at,
        "mappings": mappings,
        "mapping_counts": dict(Counter(row["mapping_status"] for row in mappings)),
        "source_record_ids": sorted(index),
        "superseded_record_ids": sorted(superseded),
        "evidence_completeness": deepcopy(transaction.get("evidence_completeness")),
        "evidence_gaps": deepcopy(transaction.get("evidence_gaps")),
        "schema_findings": schema_findings,
        "reference_validation": reference_validation,
        "persistence_validation": deepcopy(persistence_validation),
        "assurance_limitations": limitations,
        "mapping_history_persisted": False,
        "reporting_obligation_assessed": False,
        "execution_authorized": False,
        "external_reporting_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": "REFERENCE_IMPLEMENTATION",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transaction", type=Path)
    parser.add_argument("--assessments", type=Path)
    args = parser.parse_args()

    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))

    result = map_dse_transaction(
        load(args.transaction),
        assessments=load(args.assessments) if args.assessments else None,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
