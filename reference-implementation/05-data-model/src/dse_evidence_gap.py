"""Manage DSE evidence gaps while preserving their history."""

from copy import deepcopy
from uuid import uuid4

from dse_record import (
    EVIDENCE_CATEGORIES,
    timestamp,
    require_identifier,
)

from dse_transaction import reset_evidence_assessment


GAP_TYPES = frozenset({
    "MISSING_REQUIRED_RECORD",
    "MISSING_REQUIRED_FIELD",
    "UNRESOLVED_REFERENCE",
    "INVALID_RECORD",
    "DUPLICATE_RECORD_IDENTIFIER",
    "TRANSACTION_IDENTIFIER_MISMATCH",
    "VERSION_INFORMATION_MISSING",
    "INTEGRITY_UNVERIFIED",
    "OTHER",
})


def validate_transaction_structure(transaction):

    if not isinstance(transaction, dict):
        raise ValueError(
            "Transaction must be a mapping."
        )

    require_identifier(
        transaction.get("transaction_id"),
        "transaction_id",
    )

    if transaction.get("schema_id") != "DSE-SCH-002":
        raise ValueError(
            "Invalid transaction schema identifier."
        )

    if transaction.get("schema_version") != "1.0":
        raise ValueError(
            "Unsupported transaction schema version."
        )

    if transaction.get("operational_use_authorized") is not False:
        raise ValueError(
            "Operational use is not authorized."
        )

    if not isinstance(transaction.get("records"), list):
        raise ValueError(
            "Transaction records must be a list."
        )

    if not isinstance(
        transaction.get("evidence_gaps"),
        list,
    ):
        raise ValueError(
            "Evidence gaps must be a list."
        )


def validate_identifier_list(values, field_name):

    if not isinstance(values, list):
        raise ValueError(
            f"{field_name} must be a list."
        )

    for value in values:

        require_identifier(
            value,
            field_name,
        )

    if len(values) != len(set(values)):
        raise ValueError(
            f"Duplicate identifiers in {field_name}."
        )


def build_record_index(transaction):

    index = {}

    for record in transaction["records"]:

        if not isinstance(record, dict):
            raise ValueError(
                "Invalid evidence record."
            )

        record_id = record.get("record_id")

        require_identifier(
            record_id,
            "record_id",
        )

        if record_id in index:
            raise ValueError(
                "Duplicate evidence record identifier."
            )

        if record.get("transaction_id") != (
            transaction["transaction_id"]
        ):
            raise ValueError(
                "Evidence record transaction mismatch."
            )

        index[record_id] = record

    return index


def gap_signature(gap):

    return (
        gap.get("evidence_category"),
        gap.get("gap_type"),
        gap.get("expected_record_id"),
        tuple(sorted(
            gap.get("related_record_ids", [])
        )),
        gap.get("description"),
    )


def build_evidence_gap(
    transaction_id,
    gap_type,
    description,
    evidence_category=None,
    expected_record_id=None,
    related_record_ids=None,
    gap_id=None,
):

    require_identifier(
        transaction_id,
        "transaction_id",
    )

    require_identifier(
        description,
        "description",
    )

    if (
        not isinstance(gap_type, str)
        or gap_type not in GAP_TYPES
    ):
        raise ValueError(
            "Unsupported evidence gap type."
        )

    if evidence_category is not None:

        if (
            not isinstance(evidence_category, str)
            or evidence_category not in EVIDENCE_CATEGORIES
        ):
            raise ValueError(
                "Invalid evidence category."
            )

    if expected_record_id is not None:

        require_identifier(
            expected_record_id,
            "expected_record_id",
        )

    if related_record_ids is None:
        related_record_ids = []

    validate_identifier_list(
        related_record_ids,
        "related_record_ids",
    )

    if gap_id is None:

        gap_id = (
            f"{transaction_id}-GAP-"
            f"{uuid4().hex}"
        )

    require_identifier(
        gap_id,
        "gap_id",
    )

    return {
        "gap_id": gap_id,
        "transaction_id": transaction_id,
        "evidence_category": evidence_category,
        "gap_type": gap_type,
        "gap_status": "OPEN",
        "expected_record_id": expected_record_id,
        "related_record_ids": deepcopy(
            related_record_ids
        ),
        "detected_at": timestamp(),
        "description": description,
        "resolved_at": None,
        "resolution_record_ids": [],
    }


def invalidate_assessment(transaction):

    reset_evidence_assessment(transaction)

    transaction["updated_at"] = timestamp()

    return transaction


def register_evidence_gap(
    transaction,
    gap_type,
    description,
    evidence_category=None,
    expected_record_id=None,
    related_record_ids=None,
    gap_id=None,
):

    validate_transaction_structure(
        transaction
    )

    gap = build_evidence_gap(
        transaction_id=transaction[
            "transaction_id"
        ],
        gap_type=gap_type,
        description=description,
        evidence_category=evidence_category,
        expected_record_id=expected_record_id,
        related_record_ids=related_record_ids,
        gap_id=gap_id,
    )

    result = deepcopy(transaction)

    existing_ids = set()

    for existing in result["evidence_gaps"]:

        existing_id = existing["gap_id"]

        if existing_id in existing_ids:
            raise ValueError(
                "Duplicate existing gap identifier."
            )

        existing_ids.add(existing_id)

        if existing["transaction_id"] != (
            result["transaction_id"]
        ):
            raise ValueError(
                "Evidence gap transaction mismatch."
            )

    if gap["gap_id"] in existing_ids:
        raise ValueError(
            "Duplicate evidence gap identifier."
        )

    for existing in result["evidence_gaps"]:

        if (
            existing["gap_status"] == "OPEN"
            and gap_signature(existing)
            == gap_signature(gap)
        ):

            return result

    result["evidence_gaps"].append(gap)

    return invalidate_assessment(result)


def register_validation_findings(
    transaction,
    validation_result,
):

    validate_transaction_structure(
        transaction
    )

    if not isinstance(validation_result, dict):
        raise ValueError(
            "Validation result must be a mapping."
        )

    if validation_result.get("validation_type") != (
        "DSE_COMPLETENESS"
    ):
        raise ValueError(
            "Unsupported validation result type."
        )

    if validation_result.get("transaction_id") != (
        transaction["transaction_id"]
    ):
        raise ValueError(
            "Validation result transaction mismatch."
        )

    if validation_result.get(
        "operational_use_authorized"
    ) is not False:
        raise ValueError(
            "Operational use is not authorized."
        )

    if validation_result.get(
        "execution_authorized"
    ) is not False:
        raise ValueError(
            "Execution authorization is not permitted."
        )

    findings = validation_result.get("issues")

    if not isinstance(findings, list):
        raise ValueError(
            "Validation issues must be a list."
        )

    if (
        type(validation_result.get("issue_count"))
        is not int
        or validation_result["issue_count"]
        != len(findings)
    ):
        raise ValueError(
            "Validation issue count mismatch."
        )

    status = validation_result.get(
        "completeness_status"
    )

    if status not in (
        "COMPLETE",
        "INCOMPLETE",
        "UNDETERMINED",
    ):
        raise ValueError(
            "Invalid completeness status."
        )

    finding_statuses = set()

    for finding in findings:

        if not isinstance(finding, dict):
            raise ValueError(
                "Invalid validation finding."
            )

        finding_status = finding.get("status")

        if finding_status not in (
            "INCOMPLETE",
            "UNDETERMINED",
        ):
            raise ValueError(
                "Invalid validation finding status."
            )

        finding_statuses.add(
            finding_status
        )

    expected_status = next(
        (
            value
            for value in (
                "INCOMPLETE",
                "UNDETERMINED",
            )
            if value in finding_statuses
        ),
        "COMPLETE",
    )

    if status != expected_status:
        raise ValueError(
            "Completeness status contradicts findings."
        )

    result = deepcopy(transaction)

    for finding in findings:

        description = finding.get(
            "description"
        )

        require_identifier(
            description,
            "description",
        )

        # Existing open gaps are already preserved.
        # Do not create another gap describing the same gap.

        if any(
            gap["gap_status"] == "OPEN"
            and description
            == f'Existing open gap: {gap["gap_id"]}.'
            for gap in result["evidence_gaps"]
        ):
            continue

        record_id = finding.get(
            "record_id"
        )

        related_record_ids = (
            [record_id]
            if record_id is not None
            else []
        )

        result = register_evidence_gap(
            transaction=result,
            gap_type=finding["gap_type"],
            description=description,
            evidence_category=finding.get(
                "evidence_category"
            ),
            expected_record_id=finding.get(
                "expected_record_id"
            ),
            related_record_ids=related_record_ids,
        )

    return result


def resolve_evidence_gap(
    transaction,
    gap_id,
    resolution_record_ids,
):

    validate_transaction_structure(
        transaction
    )

    require_identifier(
        gap_id,
        "gap_id",
    )

    validate_identifier_list(
        resolution_record_ids,
        "resolution_record_ids",
    )

    if not resolution_record_ids:
        raise ValueError(
            "Resolution evidence is required."
        )

    record_index = build_record_index(
        transaction
    )

    for record_id in resolution_record_ids:

        if record_id not in record_index:
            raise ValueError(
                "Resolution evidence record not found."
            )

    result = deepcopy(transaction)

    matches = [
        gap
        for gap in result["evidence_gaps"]
        if gap["gap_id"] == gap_id
    ]

    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one matching evidence gap."
        )

    gap = matches[0]

    if gap["transaction_id"] != (
        result["transaction_id"]
    ):
        raise ValueError(
            "Evidence gap transaction mismatch."
        )

    if gap["gap_status"] == "RESOLVED":

        if set(gap["resolution_record_ids"]) == set(
            resolution_record_ids
        ):
            return result

        raise ValueError(
            "Existing resolution evidence cannot be overwritten."
        )

    if gap["gap_status"] != "OPEN":
        raise ValueError(
            "Invalid evidence gap status."
        )

    gap["gap_status"] = "RESOLVED"

    gap["resolved_at"] = timestamp()

    gap["resolution_record_ids"] = deepcopy(
        resolution_record_ids
    )

    return invalidate_assessment(result)
