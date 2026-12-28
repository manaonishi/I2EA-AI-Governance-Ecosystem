from copy import deepcopy

from dse_record import (
    timestamp,
    require_identifier,
    optional_identifier,
)


def create_dse_transaction(
    transaction_id,
    parent_transaction_id=None,
    related_transaction_ids=None,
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

    if related_transaction_ids is None:
        related_transaction_ids = []

    if not isinstance(
        related_transaction_ids,
        list,
    ):
        raise ValueError(
            "Related transaction identifiers must be a list."
        )

    related_ids = []

    for identifier in related_transaction_ids:
        identifier = require_identifier(
            identifier,
            "related_transaction_id",
        )

        if identifier == transaction_id:
            raise ValueError(
                "A transaction cannot reference itself "
                "as a related transaction."
            )

        if identifier in related_ids:
            raise ValueError(
                "Duplicate related transaction identifier."
            )

        related_ids.append(identifier)

    created_at = timestamp()

    return {
        "schema_id": "DSE-SCH-002",
        "schema_version": "1.0",
        "data_model_id": "DSE-DM-001",
        "data_model_version": "1.0",
        "transaction_id": transaction_id,
        "parent_transaction_id": parent_transaction_id,
        "related_transaction_ids": related_ids,
        "transaction_status": "OPEN",
        "evidence_completeness": {
            "status": "NOT_ASSESSED",
            "checked_at": None,
            "validation_configuration_id": None,
            "validation_configuration_version": None,
        },
        "created_at": created_at,
        "updated_at": created_at,
        "records": [],
        "evidence_gaps": [],
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
        "operational_use_authorized": False,
    }


def reset_evidence_assessment(transaction):
    transaction["evidence_completeness"] = {
        "status": "NOT_ASSESSED",
        "checked_at": None,
        "validation_configuration_id": None,
        "validation_configuration_version": None,
    }


def append_dse_record(transaction, record):
    if not isinstance(transaction, dict):
        raise ValueError("Invalid DSE transaction.")

    if not isinstance(record, dict):
        raise ValueError("Invalid DSE record.")

    if transaction.get("schema_id") != "DSE-SCH-002":
        raise ValueError(
            "Invalid transaction schema identifier."
        )

    if record.get("schema_id") != "DSE-SCH-001":
        raise ValueError(
            "Invalid record schema identifier."
        )

    if record.get("schema_version") != "1.0":
        raise ValueError(
            "Unsupported record schema version."
        )

    if (
        record.get("transaction_id")
        != transaction.get("transaction_id")
    ):
        raise ValueError(
            "Record transaction identifier mismatch."
        )

    if (
        record.get("parent_transaction_id")
        != transaction.get("parent_transaction_id")
    ):
        raise ValueError(
            "Record parent transaction identifier mismatch."
        )

    if record.get(
        "operational_use_authorized"
    ) is not False:
        raise ValueError(
            "Operational authorization is not permitted."
        )

    record_id = require_identifier(
        record.get("record_id"),
        "record_id",
    )

    existing_records = transaction.get("records")

    if not isinstance(existing_records, list):
        raise ValueError(
            "Invalid transaction record collection."
        )

    existing_ids = {
        require_identifier(
            existing.get("record_id"),
            "existing_record_id",
        )
        for existing in existing_records
    }

    if record_id in existing_ids:
        raise ValueError(
            "Duplicate DSE record identifier."
        )

    updated = deepcopy(transaction)

    updated["records"].append(
        deepcopy(record)
    )

    reset_evidence_assessment(updated)

    updated["updated_at"] = timestamp()

    return updated


def close_dse_transaction(transaction):
    if not isinstance(transaction, dict):
        raise ValueError("Invalid DSE transaction.")

    status = transaction.get("transaction_status")

    if status not in {"OPEN", "CLOSED"}:
        raise ValueError(
            "Invalid transaction status."
        )

    updated = deepcopy(transaction)

    if status == "CLOSED":
        return updated

    updated["transaction_status"] = "CLOSED"

    reset_evidence_assessment(updated)

    updated["updated_at"] = timestamp()

    return updated
