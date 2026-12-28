"""Append-only DSE persistence and hash-chain verification."""

import hashlib
import json
import os
import tempfile

from copy import deepcopy
from pathlib import Path

from dse_record import timestamp

from dse_completeness_validation import schema_errors


STORE_SCHEMA_ID = "DSE-STORE-001"
STORE_SCHEMA_VERSION = "1.0"

ENTRY_TYPES = {
    "TRANSACTION_SNAPSHOT",
    "ASSESSMENT_RECORD",
}


def canonical_bytes(value):
    """Serialize JSON consistently for hash calculation."""

    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def calculate_hash(value):

    return hashlib.sha256(
        canonical_bytes(value)
    ).hexdigest()


def valid_identifier(value):

    return (
        isinstance(value, str)
        and bool(value.strip())
    )


def unique_mapping(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise ValueError(
                f"Duplicate JSON key: {key}"
            )

        result[key] = value

    return result


def reject_constant(value):

    raise ValueError(
        f"Invalid JSON constant: {value}"
    )


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_mapping,
        parse_constant=reject_constant,
    )


def entry_filename(sequence):

    return f"{sequence:012d}.json"


def validate_payload(entry_type, payload):

    if not isinstance(payload, dict):

        raise ValueError(
            "The payload must be a mapping."
        )

    if not valid_identifier(
        payload.get("transaction_id")
    ):

        raise ValueError(
            "Invalid transaction identifier."
        )

    if payload.get(
        "operational_use_authorized"
    ) is not False:

        raise ValueError(
            "Operational use is not authorized."
        )

    if payload.get(
        "implementation_environment"
    ) != "REFERENCE_IMPLEMENTATION":

        raise ValueError(
            "Invalid implementation environment."
        )

    if entry_type == "TRANSACTION_SNAPSHOT":

        errors = schema_errors(payload)

        if errors:

            raise ValueError(
                "The transaction does not satisfy its schema."
            )

    elif entry_type == "ASSESSMENT_RECORD":

        if not valid_identifier(
            payload.get("assessment_id")
        ):

            raise ValueError(
                "Invalid assessment identifier."
            )

        if payload.get(
            "execution_authorized"
        ) is not False:

            raise ValueError(
                "Execution is not authorized."
            )

    else:

        raise ValueError(
            "Unsupported persistence entry type."
        )


def verify_snapshot_progression(previous, current):
    """Prevent removal or replacement of earlier evidence."""

    for field in (
        "transaction_id",
        "parent_transaction_id",
        "created_at",
        "schema_id",
        "schema_version",
        "data_model_id",
        "data_model_version",
    ):

        if previous.get(field) != current.get(field):

            raise ValueError(
                f"Immutable transaction field changed: {field}"
            )

    previous_records = previous["records"]
    current_records = current["records"]

    if len(current_records) < len(previous_records):

        raise ValueError(
            "Previously stored evidence was removed."
        )

    for position, record in enumerate(
        previous_records
    ):

        if canonical_bytes(record) != canonical_bytes(
            current_records[position]
        ):

            raise ValueError(
                "Previously stored evidence was modified or reordered."
            )

    record_ids = [
        record["record_id"]
        for record in current_records
    ]

    if len(record_ids) != len(set(record_ids)):

        raise ValueError(
            "Duplicate evidence record identifiers."
        )

    if not set(
        previous["related_transaction_ids"]
    ).issubset(
        current["related_transaction_ids"]
    ):

        raise ValueError(
            "Previously recorded transaction relationships were removed."
        )

    if (
        previous["transaction_status"] == "CLOSED"
        and current["transaction_status"] != "CLOSED"
    ):

        raise ValueError(
            "A closed transaction cannot be reopened."
        )

    previous_gaps = {
        gap["gap_id"]: gap
        for gap in previous["evidence_gaps"]
    }

    current_gaps = {
        gap["gap_id"]: gap
        for gap in current["evidence_gaps"]
    }

    if len(current_gaps) != len(
        current["evidence_gaps"]
    ):

        raise ValueError(
            "Duplicate evidence gap identifiers."
        )

    for gap_id, old_gap in previous_gaps.items():

        if gap_id not in current_gaps:

            raise ValueError(
                "A previously recorded evidence gap was removed."
            )

        new_gap = current_gaps[gap_id]

        if canonical_bytes(old_gap) == canonical_bytes(
            new_gap
        ):

            continue

        if old_gap["gap_status"] == "RESOLVED":

            raise ValueError(
                "A resolved evidence gap was modified."
            )

        if new_gap["gap_status"] != "RESOLVED":

            raise ValueError(
                "Invalid evidence gap transition."
            )

        mutable_fields = {
            "gap_status",
            "resolved_at",
            "resolution_record_ids",
        }

        for field, value in old_gap.items():

            if field in mutable_fields:

                continue

            if canonical_bytes(value) != canonical_bytes(
                new_gap.get(field)
            ):

                raise ValueError(
                    f"Immutable evidence gap field changed: {field}"
                )

        if not set(
            new_gap["resolution_record_ids"]
        ).issubset(record_ids):

            raise ValueError(
                "Evidence gap resolution records are unavailable."
            )


def validate_history_entry(
    entry,
    snapshots,
    assessment_ids,
):

    entry_type = entry["entry_type"]
    payload = entry["payload"]
    transaction_id = entry["transaction_id"]

    validate_payload(entry_type, payload)

    if payload["transaction_id"] != transaction_id:

        raise ValueError(
            "Entry and payload transaction identifiers differ."
        )

    if entry_type == "TRANSACTION_SNAPSHOT":

        record_ids = [
            record["record_id"]
            for record in payload["records"]
        ]

        if len(record_ids) != len(set(record_ids)):

            raise ValueError(
                "Duplicate evidence record identifiers."
            )

        gap_ids = [
            gap["gap_id"]
            for gap in payload["evidence_gaps"]
        ]

        if len(gap_ids) != len(set(gap_ids)):

            raise ValueError(
                "Duplicate evidence gap identifiers."
            )

        for record in payload["records"]:

            if record["transaction_id"] != transaction_id:

                raise ValueError(
                    "Evidence record transaction mismatch."
                )

            if record["parent_transaction_id"] != payload[
                "parent_transaction_id"
            ]:

                raise ValueError(
                    "Evidence record parent transaction mismatch."
                )

        previous = snapshots.get(transaction_id)

        if previous is not None:

            verify_snapshot_progression(
                previous["payload"],
                payload,
            )

        snapshots[transaction_id] = entry

    else:

        assessment_id = payload["assessment_id"]

        if assessment_id in assessment_ids:

            raise ValueError(
                "Duplicate assessment identifier."
            )

        snapshot = snapshots.get(transaction_id)

        if snapshot is None:

            raise ValueError(
                "No stored transaction snapshot for the assessment."
            )

        if entry.get(
            "assessment_snapshot_hash"
        ) != snapshot["entry_hash"]:

            raise ValueError(
                "Assessment snapshot reference mismatch."
            )

        transaction = snapshot["payload"]

        if canonical_bytes(
            payload.get("resulting_assessment")
        ) != canonical_bytes(
            transaction["evidence_completeness"]
        ):

            raise ValueError(
                "Assessment and stored transaction state differ."
            )

        if canonical_bytes(
            payload.get("resulting_evidence_gaps")
        ) != canonical_bytes(
            transaction["evidence_gaps"]
        ):

            raise ValueError(
                "Assessment and stored evidence gaps differ."
            )

        expected_record_ids = [
            record["record_id"]
            for record in transaction["records"]
        ]

        if payload.get(
            "assessed_record_ids"
        ) != expected_record_ids:

            raise ValueError(
                "Assessment and stored evidence records differ."
            )

        assessment_ids.add(assessment_id)


def inspect_store(
    store_directory,
    *,
    expected_head_hash=None,
    expected_entry_count=None,
):

    directory = Path(store_directory)

    issues = []
    entries = []
    snapshots = {}
    assessment_ids = set()

    previous_hash = None

    def issue(code, description, filename=None):

        issues.append({
            "issue_code": code,
            "description": description,
            "filename": filename,
        })

    if not directory.is_dir():

        issue(
            "STORE_UNAVAILABLE",
            "The persistence directory is unavailable.",
        )

    else:

        paths = sorted(
            directory.glob("*.json")
        )

        for sequence, path in enumerate(
            paths,
            start=1,
        ):

            try:

                if path.is_symlink():

                    raise ValueError(
                        "Symbolic links are not supported."
                    )

                if path.name != entry_filename(sequence):

                    raise ValueError(
                        "Missing or unexpected entry sequence."
                    )

                entry = load_json(path)

                if not isinstance(entry, dict):

                    raise ValueError(
                        "Invalid persistence entry."
                    )

                required_fields = {
                    "store_schema_id",
                    "store_schema_version",
                    "sequence",
                    "entry_type",
                    "transaction_id",
                    "stored_at",
                    "previous_entry_hash",
                    "payload_hash",
                    "assessment_snapshot_hash",
                    "payload",
                    "implementation_environment",
                    "operational_use_authorized",
                    "entry_hash",
                }

                if set(entry) != required_fields:

                    raise ValueError(
                        "Invalid persistence entry fields."
                    )

                if (
                    entry["store_schema_id"]
                    != STORE_SCHEMA_ID
                    or entry["store_schema_version"]
                    != STORE_SCHEMA_VERSION
                ):

                    raise ValueError(
                        "Unsupported persistence schema."
                    )

                if (
                    type(entry["sequence"]) is not int
                    or entry["sequence"] != sequence
                ):

                    raise ValueError(
                        "Invalid entry sequence."
                    )

                if entry["entry_type"] not in ENTRY_TYPES:

                    raise ValueError(
                        "Invalid persistence entry type."
                    )

                if entry["implementation_environment"] != (
                    "REFERENCE_IMPLEMENTATION"
                ):

                    raise ValueError(
                        "Invalid implementation environment."
                    )

                if entry["operational_use_authorized"] is not False:

                    raise ValueError(
                        "Invalid operational authorization."
                    )

                if not valid_identifier(
                    entry["stored_at"]
                ):

                    raise ValueError(
                        "Missing storage timestamp."
                    )

                if entry["previous_entry_hash"] != previous_hash:

                    raise ValueError(
                        "Hash-chain continuity failure."
                    )

                if entry["payload_hash"] != calculate_hash(
                    entry["payload"]
                ):

                    raise ValueError(
                        "Payload hash mismatch."
                    )

                hash_input = {
                    key: value
                    for key, value in entry.items()
                    if key != "entry_hash"
                }

                if entry["entry_hash"] != calculate_hash(
                    hash_input
                ):

                    raise ValueError(
                        "Entry hash mismatch."
                    )

                if (
                    entry["entry_type"] == "TRANSACTION_SNAPSHOT"
                    and entry["assessment_snapshot_hash"] is not None
                ):

                    raise ValueError(
                        "Unexpected assessment snapshot reference."
                    )

                validate_history_entry(
                    entry,
                    snapshots,
                    assessment_ids,
                )

                entries.append(entry)

                previous_hash = entry["entry_hash"]

            except Exception as error:

                issue(
                    "INVALID_PERSISTENCE_ENTRY",
                    str(error),
                    path.name,
                )

                break

    if expected_entry_count is not None:

        if (
            type(expected_entry_count) is not int
            or expected_entry_count < 0
        ):

            issue(
                "INVALID_EXPECTED_ENTRY_COUNT",
                "The expected entry count is invalid.",
            )

        elif len(entries) != expected_entry_count:

            issue(
                "ENTRY_COUNT_MISMATCH",
                "The verified entry count differs from the expected count.",
            )

    if expected_head_hash is not None:

        if previous_hash != expected_head_hash:

            issue(
                "HEAD_HASH_MISMATCH",
                "The verified head hash differs from the expected hash.",
            )

    if not directory.is_dir():

        integrity_status = "UNDETERMINED"

    elif issues:

        integrity_status = "INVALID"

    else:

        integrity_status = "VALID"

    return {
        "validation_type": "DSE_PERSISTENCE_INTEGRITY",
        "integrity_status": integrity_status,
        "checked_at": timestamp(),
        "verified_entry_count": len(entries),
        "head_hash": previous_hash,
        "expected_head_hash": expected_head_hash,
        "expected_entry_count": expected_entry_count,
        "checkpoint_comparison_performed": (
            expected_head_hash is not None
            or expected_entry_count is not None
        ),
        "issue_count": len(issues),
        "issues": issues,
        "entries": entries,
        "latest_snapshots": snapshots,
        "assessment_ids": sorted(assessment_ids),
        "external_checkpoint_authenticity_verified": False,
        "evidence_completeness_assessed": False,
        "evidence_coverage_assessed": False,
        "independent_validation_completed": False,
        "execution_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
    }


def verify_dse_store(
    store_directory,
    *,
    expected_head_hash=None,
    expected_entry_count=None,
):

    result = inspect_store(
        store_directory,
        expected_head_hash=expected_head_hash,
        expected_entry_count=expected_entry_count,
    )

    return {
        key: value
        for key, value in result.items()
        if key not in (
            "entries",
            "latest_snapshots",
            "assessment_ids",
        )
    }


def append_entry(
    store_directory,
    entry_type,
    payload,
):

    validate_payload(entry_type, payload)

    directory = Path(store_directory)

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Reject concurrent writers.
    # A stale lock requires manual recovery.

    lock_path = directory / ".write.lock"

    lock_fd = os.open(
        lock_path,
        os.O_CREAT | os.O_EXCL | os.O_WRONLY,
        0o600,
    )

    os.close(lock_fd)

    temporary_path = None

    try:

        inspection = inspect_store(directory)

        if inspection["integrity_status"] != "VALID":

            raise ValueError(
                "Cannot append to an invalid persistence store."
            )

        transaction_id = payload["transaction_id"]

        sequence = (
            inspection["verified_entry_count"] + 1
        )

        snapshot_hash = None

        if entry_type == "ASSESSMENT_RECORD":

            snapshot = inspection[
                "latest_snapshots"
            ].get(transaction_id)

            if snapshot is None:

                raise ValueError(
                    "Save the transaction snapshot before its assessment."
                )

            snapshot_hash = snapshot["entry_hash"]

        entry = {
            "store_schema_id": STORE_SCHEMA_ID,
            "store_schema_version": STORE_SCHEMA_VERSION,
            "sequence": sequence,
            "entry_type": entry_type,
            "transaction_id": transaction_id,
            "stored_at": timestamp(),
            "previous_entry_hash": inspection["head_hash"],
            "payload_hash": calculate_hash(payload),
            "assessment_snapshot_hash": snapshot_hash,
            "payload": deepcopy(payload),
            "implementation_environment": (
                "REFERENCE_IMPLEMENTATION"
            ),
            "operational_use_authorized": False,
        }

        entry["entry_hash"] = calculate_hash(entry)

        validate_history_entry(
            entry,
            inspection["latest_snapshots"],
            set(inspection["assessment_ids"]),
        )

        destination = directory / entry_filename(
            sequence
        )

        # Write to a temporary file first.
        # Publish without replacing any existing entry.

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=directory,
            prefix=".pending-",
            suffix=".tmp",
            delete=False,
        ) as stream:

            temporary_path = Path(stream.name)

            stream.write(
                canonical_bytes(entry)
            )

            stream.flush()

            os.fsync(stream.fileno())

        os.link(
            temporary_path,
            destination,
        )

        return {
            "transaction_id": transaction_id,
            "entry_type": entry_type,
            "sequence": sequence,
            "entry_hash": entry["entry_hash"],
            "previous_entry_hash": entry[
                "previous_entry_hash"
            ],
            "payload_hash": entry["payload_hash"],
            "stored_at": entry["stored_at"],
            "filename": destination.name,
            "persistence_status": "STORED",
            "execution_authorized": False,
            "operational_use_authorized": False,
            "implementation_environment": (
                "REFERENCE_IMPLEMENTATION"
            ),
        }

    finally:

        try:

            if temporary_path is not None:

                temporary_path.unlink(
                    missing_ok=True
                )

        finally:

            lock_path.unlink(
                missing_ok=True
            )


def persist_dse_transaction(
    store_directory,
    transaction,
):

    return append_entry(
        store_directory,
        "TRANSACTION_SNAPSHOT",
        transaction,
    )


def persist_dse_assessment(
    store_directory,
    assessment_record,
):

    return append_entry(
        store_directory,
        "ASSESSMENT_RECORD",
        assessment_record,
    )


def load_dse_transaction(
    store_directory,
    transaction_id,
):

    if not valid_identifier(transaction_id):

        raise ValueError(
            "Invalid transaction identifier."
        )

    inspection = inspect_store(
        store_directory
    )

    if inspection["integrity_status"] != "VALID":

        raise ValueError(
            "The persistence store could not be verified."
        )

    entry = inspection[
        "latest_snapshots"
    ].get(transaction_id)

    if entry is None:

        raise KeyError(transaction_id)

    return deepcopy(entry["payload"])


def load_dse_history(
    store_directory,
    transaction_id,
):

    if not valid_identifier(transaction_id):

        raise ValueError(
            "Invalid transaction identifier."
        )

    inspection = inspect_store(
        store_directory
    )

    if inspection["integrity_status"] != "VALID":

        raise ValueError(
            "The persistence store could not be verified."
        )

    return [
        deepcopy(entry)
        for entry in inspection["entries"]
        if entry["transaction_id"] == transaction_id
    ]
