from dse_record import (
    EVIDENCE_CATEGORIES,
    timestamp,
)


REFERENCE_RELATIONSHIPS = frozenset({
    "DERIVED_FROM",
    "BASED_ON",
    "REFERENCES",
    "APPLIES_TO",
    "AUTHORIZED_BY",
    "ENFORCES",
    "RESULTS_FROM",
    "SUPERSEDES",
    "RELATED_TO",
})


def valid_identifier(value):
    return (
        isinstance(value, str)
        and bool(value.strip())
    )


def validate_dse_references(
    transaction,
    related_transactions=None,
):
    """
    Independently validate DSE reference integrity.

    This function does not modify the supplied evidence,
    determine evidence completeness, or authorize execution.
    """

    if not isinstance(transaction, dict):
        raise ValueError("Invalid DSE transaction.")

    if related_transactions is None:
        related_transactions = []

    if not isinstance(related_transactions, list):
        raise ValueError(
            "Related transactions must be a list."
        )

    transaction_id = transaction.get("transaction_id")

    parent_transaction_id = transaction.get(
        "parent_transaction_id"
    )

    issues = []
    record_index = {}
    transaction_index = {}
    validated_reference_count = 0

    def add_issue(
        issue_code,
        description,
        record_id=None,
        referenced_record_id=None,
        referenced_transaction_id=None,
        status="INVALID",
    ):
        issues.append({
            "issue_code": issue_code,
            "status": status,
            "record_id": record_id,
            "referenced_record_id": referenced_record_id,
            "referenced_transaction_id": (
                referenced_transaction_id
            ),
            "description": description,
        })

    # 1. Validate transaction identifiers and relationships

    if not valid_identifier(transaction_id):
        add_issue(
            "INVALID_TRANSACTION_IDENTIFIER",
            "The transaction identifier is missing or invalid.",
        )

    if (
        parent_transaction_id is not None
        and not valid_identifier(parent_transaction_id)
    ):
        add_issue(
            "INVALID_PARENT_TRANSACTION_IDENTIFIER",
            "The parent transaction identifier is invalid.",
        )

    if (
        valid_identifier(transaction_id)
        and parent_transaction_id == transaction_id
    ):
        add_issue(
            "SELF_PARENT_TRANSACTION",
            "A transaction cannot be its own parent.",
        )

    declared_related = transaction.get(
        "related_transaction_ids"
    )

    allowed_transaction_ids = set()

    if not isinstance(declared_related, list):
        add_issue(
            "INVALID_RELATED_TRANSACTION_COLLECTION",
            "Related transaction identifiers must be a list.",
        )
    else:
        for identifier in declared_related:

            if not valid_identifier(identifier):
                add_issue(
                    "INVALID_RELATED_TRANSACTION_IDENTIFIER",
                    "A related transaction identifier is invalid.",
                )
                continue

            if identifier == transaction_id:
                add_issue(
                    "SELF_RELATED_TRANSACTION",
                    "A transaction cannot reference itself "
                    "as a related transaction.",
                )
                continue

            if identifier in allowed_transaction_ids:
                add_issue(
                    "DUPLICATE_RELATED_TRANSACTION_IDENTIFIER",
                    "A related transaction identifier is duplicated.",
                    referenced_transaction_id=identifier,
                )
                continue

            allowed_transaction_ids.add(identifier)

    if (
        valid_identifier(parent_transaction_id)
        and parent_transaction_id != transaction_id
    ):
        allowed_transaction_ids.add(
            parent_transaction_id
        )

    # 2. Build transaction and record indexes

    def index_transaction(item):

        if not isinstance(item, dict):
            add_issue(
                "INVALID_TRANSACTION",
                "A supplied transaction is not a dictionary.",
            )
            return

        item_id = item.get("transaction_id")

        if not valid_identifier(item_id):
            add_issue(
                "INVALID_TRANSACTION_IDENTIFIER",
                "A supplied transaction has an invalid identifier.",
            )
            return

        if item_id in transaction_index:
            add_issue(
                "DUPLICATE_TRANSACTION_IDENTIFIER",
                "A transaction identifier is duplicated.",
                referenced_transaction_id=item_id,
            )
            return

        transaction_index[item_id] = item

        records = item.get("records")

        if not isinstance(records, list):
            add_issue(
                "INVALID_RECORD_COLLECTION",
                "The transaction record collection is invalid.",
                referenced_transaction_id=item_id,
            )
            return

        for record in records:

            if not isinstance(record, dict):
                add_issue(
                    "INVALID_RECORD",
                    "A supplied record is not a dictionary.",
                    referenced_transaction_id=item_id,
                )
                continue

            record_id = record.get("record_id")

            if not valid_identifier(record_id):
                add_issue(
                    "INVALID_RECORD_IDENTIFIER",
                    "A record identifier is missing or invalid.",
                    referenced_transaction_id=item_id,
                )
                continue

            if record_id in record_index:
                add_issue(
                    "DUPLICATE_RECORD_IDENTIFIER",
                    "A record identifier is duplicated.",
                    record_id=record_id,
                    referenced_transaction_id=item_id,
                )
            else:
                record_index[record_id] = record

            if record.get("transaction_id") != item_id:
                add_issue(
                    "RECORD_TRANSACTION_IDENTIFIER_MISMATCH",
                    "The record does not belong to "
                    "its containing transaction.",
                    record_id=record_id,
                    referenced_transaction_id=item_id,
                )

            if (
                record.get("parent_transaction_id")
                != item.get("parent_transaction_id")
            ):
                add_issue(
                    "RECORD_PARENT_TRANSACTION_MISMATCH",
                    "The record parent transaction identifier "
                    "does not match its containing transaction.",
                    record_id=record_id,
                )

            category = record.get("evidence_category")

            if (
                not isinstance(category, str)
                or category not in EVIDENCE_CATEGORIES
            ):
                add_issue(
                    "INVALID_EVIDENCE_CATEGORY",
                    "The record evidence category is invalid.",
                    record_id=record_id,
                )

    index_transaction(transaction)

    for related in related_transactions:
        index_transaction(related)

    # 3. Validate references originating from the target transaction

    records = transaction.get("records")

    if not isinstance(records, list):
        records = []

    supersession_edges = {}

    for record in records:

        if not isinstance(record, dict):
            continue

        record_id = record.get("record_id")

        if not valid_identifier(record_id):
            continue

        category = record.get("evidence_category")

        references = record.get("record_references")

        if not isinstance(references, list):
            add_issue(
                "INVALID_REFERENCE_COLLECTION",
                "Record references must be a list.",
                record_id=record_id,
            )
            continue

        seen_references = set()
        supersession_references = []

        for reference in references:

            issue_count_before = len(issues)

            if not isinstance(reference, dict):
                add_issue(
                    "INVALID_REFERENCE",
                    "A record reference is invalid.",
                    record_id=record_id,
                )
                continue

            target_id = reference.get("record_id")

            target_transaction_id = reference.get(
                "transaction_id"
            )

            target_category = reference.get(
                "evidence_category"
            )

            relationship = reference.get("relationship")

            if not all(
                valid_identifier(value)
                for value in (
                    target_id,
                    target_transaction_id,
                    target_category,
                    relationship,
                )
            ):
                add_issue(
                    "INVALID_REFERENCE_FIELDS",
                    "A reference contains missing or invalid fields.",
                    record_id=record_id,
                )
                continue

            reference_key = (
                target_id,
                target_transaction_id,
                target_category,
                relationship,
            )

            if reference_key in seen_references:
                add_issue(
                    "DUPLICATE_REFERENCE",
                    "An identical record reference is duplicated.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                )

            seen_references.add(reference_key)

            if relationship not in REFERENCE_RELATIONSHIPS:
                add_issue(
                    "INVALID_REFERENCE_RELATIONSHIP",
                    "The reference relationship is unsupported.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                )

            if target_category not in EVIDENCE_CATEGORIES:
                add_issue(
                    "INVALID_REFERENCE_CATEGORY",
                    "The referenced evidence category is invalid.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                )

            if target_id == record_id:
                add_issue(
                    "SELF_REFERENCE",
                    "A record cannot reference itself.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                )
                continue

            if relationship == "SUPERSEDES":
                supersession_references.append(reference)

            # Cross-transaction references require
            # an explicitly declared relationship.

            if (
                target_transaction_id != transaction_id
                and target_transaction_id
                not in allowed_transaction_ids
            ):
                add_issue(
                    "UNDECLARED_CROSS_TRANSACTION_REFERENCE",
                    "The referenced transaction is not "
                    "explicitly related to the target transaction.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                    referenced_transaction_id=(
                        target_transaction_id
                    ),
                )
                continue

            if target_transaction_id not in transaction_index:
                add_issue(
                    "REFERENCED_TRANSACTION_UNAVAILABLE",
                    "The referenced transaction was not supplied.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                    referenced_transaction_id=(
                        target_transaction_id
                    ),
                    status="UNDETERMINED",
                )
                continue

            target = record_index.get(target_id)

            if target is None:
                add_issue(
                    "UNRESOLVED_RECORD_REFERENCE",
                    "The referenced record does not exist "
                    "in the supplied evidence.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                    referenced_transaction_id=(
                        target_transaction_id
                    ),
                )
                continue

            if (
                target.get("transaction_id")
                != target_transaction_id
            ):
                add_issue(
                    "REFERENCE_TRANSACTION_MISMATCH",
                    "The referenced transaction identifier "
                    "does not match the target record.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                    referenced_transaction_id=(
                        target_transaction_id
                    ),
                )

            if (
                target.get("evidence_category")
                != target_category
            ):
                add_issue(
                    "REFERENCE_CATEGORY_MISMATCH",
                    "The referenced evidence category "
                    "does not match the target record.",
                    record_id=record_id,
                    referenced_record_id=target_id,
                )

            if len(issues) == issue_count_before:
                validated_reference_count += 1

        # 4. Validate correction and supersession relationships

        supersedes_id = record.get(
            "supersedes_record_id"
        )

        if supersedes_id is None:

            if supersession_references:
                add_issue(
                    "UNDECLARED_SUPERSESSION",
                    "A SUPERSEDES reference exists without "
                    "a supersedes_record_id.",
                    record_id=record_id,
                )

            continue

        if not valid_identifier(supersedes_id):
            add_issue(
                "INVALID_SUPERSESSION_IDENTIFIER",
                "The superseded record identifier is invalid.",
                record_id=record_id,
            )
            continue

        if supersedes_id == record_id:
            add_issue(
                "SELF_SUPERSESSION",
                "A record cannot supersede itself.",
                record_id=record_id,
            )
            continue

        matching_references = [
            reference
            for reference in supersession_references
            if (
                reference.get("record_id")
                == supersedes_id
                and reference.get("transaction_id")
                == transaction_id
                and reference.get("evidence_category")
                == category
            )
        ]

        if (
            len(supersession_references) != 1
            or len(matching_references) != 1
        ):
            add_issue(
                "INVALID_SUPERSESSION_REFERENCE",
                "A correction requires exactly one matching "
                "SUPERSEDES reference within the same "
                "transaction and evidence category.",
                record_id=record_id,
                referenced_record_id=supersedes_id,
            )

        target = record_index.get(supersedes_id)

        if target is None:
            add_issue(
                "SUPERSEDED_RECORD_NOT_FOUND",
                "The superseded record does not exist.",
                record_id=record_id,
                referenced_record_id=supersedes_id,
            )
            continue

        if (
            target.get("transaction_id") != transaction_id
            or target.get("evidence_category") != category
        ):
            add_issue(
                "SUPERSESSION_SCOPE_MISMATCH",
                "A correction cannot supersede evidence "
                "from a different transaction or category.",
                record_id=record_id,
                referenced_record_id=supersedes_id,
            )
            continue

        supersession_edges[record_id] = supersedes_id

    # 5. Detect circular correction chains

    checked = set()

    for start_id in supersession_edges:

        if start_id in checked:
            continue

        visited = set()
        current_id = start_id

        while current_id in supersession_edges:

            if current_id in visited:
                add_issue(
                    "CIRCULAR_SUPERSESSION",
                    "A circular correction chain was detected.",
                    record_id=current_id,
                )
                break

            if current_id in checked:
                break

            visited.add(current_id)

            current_id = supersession_edges[
                current_id
            ]

        checked.update(visited)

    # 6. Determine reference validation status

    invalid_count = sum(
        issue["status"] == "INVALID"
        for issue in issues
    )

    undetermined_count = sum(
        issue["status"] == "UNDETERMINED"
        for issue in issues
    )

    if invalid_count:
        validation_status = "INVALID"
    elif undetermined_count:
        validation_status = "UNDETERMINED"
    else:
        validation_status = "VALID"

    return {
        "transaction_id": transaction_id,
        "validation_type": "DSE_REFERENCE_INTEGRITY",
        "validation_status": validation_status,
        "checked_at": timestamp(),
        "checked_record_count": len(records),
        "validated_reference_count": (
            validated_reference_count
        ),
        "invalid_issue_count": invalid_count,
        "undetermined_issue_count": undetermined_count,
        "issues": issues,
        "evidence_completeness_assessed": False,
        "evidence_coverage_assessed": False,
        "execution_authorized": False,
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
        "operational_use_authorized": False,
    }
