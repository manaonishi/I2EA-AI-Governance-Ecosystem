from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4


EVIDENCE_CATEGORIES = frozenset({
    "CONTENT",
    "FACT",
    "POLICY",
    "EVALUATION",
    "PROCESS",
    "DECISION_STATE",
    "AUTHORITY",
    "EXECUTION",
    "OUTCOME",
})


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def require_identifier(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"Invalid or missing identifier: {field_name}"
        )

    return value


def optional_identifier(value, field_name):
    if value is None:
        return None

    return require_identifier(value, field_name)


def build_source_reference(
    source_type,
    source_identifier,
    source_version=None,
    source_hash=None,
):
    return {
        "source_type": require_identifier(
            source_type,
            "source_type",
        ),
        "source_identifier": require_identifier(
            source_identifier,
            "source_identifier",
        ),
        "source_version": optional_identifier(
            source_version,
            "source_version",
        ),
        "source_hash": source_hash,
    }


def build_record_reference(
    record,
    relationship,
):
    if not isinstance(record, dict):
        raise ValueError("Invalid referenced record.")

    category = record.get("evidence_category")

    if category not in EVIDENCE_CATEGORIES:
        raise ValueError(
            "Invalid referenced evidence category."
        )

    return {
        "record_id": require_identifier(
            record.get("record_id"),
            "record_id",
        ),
        "transaction_id": require_identifier(
            record.get("transaction_id"),
            "transaction_id",
        ),
        "evidence_category": category,
        "relationship": require_identifier(
            relationship,
            "relationship",
        ),
    }


def build_dse_record(
    transaction_id,
    evidence_category,
    payload,
    source_references,
    record_references=None,
    parent_transaction_id=None,
    record_id=None,
    supersedes_record_id=None,
):
    transaction_id = require_identifier(
        transaction_id,
        "transaction_id",
    )

    parent_transaction_id = optional_identifier(
        parent_transaction_id,
        "parent_transaction_id",
    )

    if parent_transaction_id == transaction_id:
        raise ValueError(
            "A transaction cannot be its own parent."
        )

    if evidence_category not in EVIDENCE_CATEGORIES:
        raise ValueError("Invalid evidence category.")

    if not isinstance(payload, dict) or not payload:
        raise ValueError(
            "Payload must be a non-empty dictionary."
        )

    if "transaction_id" in payload:
        if payload["transaction_id"] != transaction_id:
            raise ValueError(
                "Payload transaction identifier mismatch."
            )

    if "parent_transaction_id" in payload:
        if payload["parent_transaction_id"] != parent_transaction_id:
            raise ValueError(
                "Payload parent transaction identifier mismatch."
            )

    if not isinstance(source_references, list):
        raise ValueError(
            "Source references must be a list."
        )

    if not source_references:
        raise ValueError(
            "At least one source reference is required."
        )

    if not all(
        isinstance(reference, dict)
        for reference in source_references
    ):
        raise ValueError("Invalid source reference.")

    if record_references is None:
        record_references = []

    if not isinstance(record_references, list):
        raise ValueError(
            "Record references must be a list."
        )

    if not all(
        isinstance(reference, dict)
        for reference in record_references
    ):
        raise ValueError("Invalid record reference.")

    if record_id is None:
        record_id = (
            f"{transaction_id}-DSE-"
            f"{evidence_category}-{uuid4().hex}"
        )

    record_id = require_identifier(
        record_id,
        "record_id",
    )

    supersedes_record_id = optional_identifier(
        supersedes_record_id,
        "supersedes_record_id",
    )

    if supersedes_record_id == record_id:
        raise ValueError(
            "A record cannot supersede itself."
        )

    for reference in record_references:
        if reference.get("record_id") == record_id:
            raise ValueError(
                "A record cannot reference itself."
            )

    if supersedes_record_id is not None:
        matching_references = [
            reference
            for reference in record_references
            if (
                reference.get("record_id")
                == supersedes_record_id
                and reference.get("transaction_id")
                == transaction_id
                and reference.get("evidence_category")
                == evidence_category
                and reference.get("relationship")
                == "SUPERSEDES"
            )
        ]

        if len(matching_references) != 1:
            raise ValueError(
                "A superseding record requires exactly one "
                "matching SUPERSEDES reference."
            )

    return {
        "schema_id": "DSE-SCH-001",
        "schema_version": "1.0",
        "record_id": record_id,
        "transaction_id": transaction_id,
        "parent_transaction_id": parent_transaction_id,
        "evidence_category": evidence_category,
        "recorded_at": timestamp(),
        "source_references": deepcopy(
            source_references
        ),
        "record_references": deepcopy(
            record_references
        ),
        "supersedes_record_id": supersedes_record_id,
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
        "operational_use_authorized": False,
        "payload": deepcopy(payload),
    }
