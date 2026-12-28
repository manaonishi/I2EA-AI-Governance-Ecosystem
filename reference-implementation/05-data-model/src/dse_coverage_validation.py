"""Validate DSE coverage against independently supplied intake records."""

from collections import defaultdict

from dse_record import timestamp


def valid_identifier(value):

    return isinstance(value, str) and bool(value.strip())


def validate_dse_coverage(
    intake_records,
    dse_transactions,
    *,
    intake_register_id=None,
    intake_register_version=None,
    intake_scope_confirmed=False,
):

    issues = []

    intake_index = defaultdict(list)
    dse_index = defaultdict(list)

    def issue(
        issue_code,
        description,
        transaction_id=None,
        status="INCOMPLETE",
    ):

        issues.append({
            "issue_code": issue_code,
            "transaction_id": transaction_id,
            "status": status,
            "description": description,
        })

    # --------------------------------------------------
    # Validate the supplied intake register.
    # --------------------------------------------------

    intake_available = isinstance(
        intake_records,
        list,
    )

    dse_available = isinstance(
        dse_transactions,
        list,
    )

    if not intake_available:

        issue(
            "INTAKE_REGISTER_UNAVAILABLE",
            "The intake register is unavailable.",
            status="UNDETERMINED",
        )

    if not dse_available:

        issue(
            "DSE_COLLECTION_UNAVAILABLE",
            "The DSE transaction collection is unavailable.",
            status="UNDETERMINED",
        )

    if not valid_identifier(intake_register_id):

        issue(
            "INTAKE_REGISTER_IDENTIFIER_MISSING",
            "The intake register identifier is unavailable.",
            status="UNDETERMINED",
        )

    if not valid_identifier(intake_register_version):

        issue(
            "INTAKE_REGISTER_VERSION_MISSING",
            "The intake register version is unavailable.",
            status="UNDETERMINED",
        )

    if intake_scope_confirmed is not True:

        issue(
            "INTAKE_SCOPE_UNCONFIRMED",
            "The intake register scope has not been confirmed.",
            status="UNDETERMINED",
        )

    # --------------------------------------------------
    # Index intake records.
    # --------------------------------------------------

    if intake_available:

        for position, record in enumerate(
            intake_records
        ):

            if not isinstance(record, dict):

                issue(
                    "INVALID_INTAKE_RECORD",
                    f"Invalid intake record at position {position}.",
                )

                continue

            transaction_id = record.get(
                "transaction_id"
            )

            if not valid_identifier(transaction_id):

                issue(
                    "INVALID_INTAKE_TRANSACTION_IDENTIFIER",
                    f"Invalid transaction identifier at position {position}.",
                )

                continue

            intake_index[
                transaction_id
            ].append(record)

    # --------------------------------------------------
    # Index DSE transactions.
    # --------------------------------------------------

    if dse_available:

        for position, transaction in enumerate(
            dse_transactions
        ):

            if not isinstance(transaction, dict):

                issue(
                    "INVALID_DSE_TRANSACTION",
                    f"Invalid DSE transaction at position {position}.",
                )

                continue

            transaction_id = transaction.get(
                "transaction_id"
            )

            if not valid_identifier(transaction_id):

                issue(
                    "INVALID_DSE_TRANSACTION_IDENTIFIER",
                    f"Invalid DSE identifier at position {position}.",
                )

                continue

            dse_index[
                transaction_id
            ].append(transaction)

            if (
                transaction.get("schema_id")
                != "DSE-SCH-002"
                or transaction.get("schema_version")
                != "1.0"
            ):

                issue(
                    "INVALID_DSE_SCHEMA_IDENTIFIER",
                    "Unsupported DSE transaction schema.",
                    transaction_id,
                )

            if transaction.get(
                "operational_use_authorized"
            ) is not False:

                issue(
                    "INVALID_OPERATIONAL_AUTHORIZATION",
                    "Operational use is not authorized.",
                    transaction_id,
                )

            if transaction.get(
                "transaction_status"
            ) not in ("OPEN", "CLOSED"):

                issue(
                    "INVALID_DSE_TRANSACTION_STATUS",
                    "Invalid DSE transaction status.",
                    transaction_id,
                )

    # --------------------------------------------------
    # Detect duplicate transaction identifiers.
    # --------------------------------------------------

    duplicate_intake_ids = sorted(
        transaction_id
        for transaction_id, records
        in intake_index.items()
        if len(records) > 1
    )

    duplicate_dse_ids = sorted(
        transaction_id
        for transaction_id, records
        in dse_index.items()
        if len(records) > 1
    )

    for transaction_id in duplicate_intake_ids:

        issue(
            "DUPLICATE_INTAKE_TRANSACTION",
            "Multiple intake records share one transaction identifier.",
            transaction_id,
        )

    for transaction_id in duplicate_dse_ids:

        issue(
            "DUPLICATE_DSE_TRANSACTION",
            "Multiple DSE transactions share one transaction identifier.",
            transaction_id,
        )

    # --------------------------------------------------
    # Reconcile intake and DSE transaction identifiers.
    # --------------------------------------------------

    intake_ids = set(intake_index)
    dse_ids = set(dse_index)

    missing_ids = []
    unmatched_ids = []
    matched_ids = []
    open_ids = []
    closed_ids = []
    unresolved_ids = []

    comparison_performed = (
        intake_available
        and dse_available
    )

    if comparison_performed:

        missing_ids = sorted(
            intake_ids - dse_ids
        )

        unmatched_ids = sorted(
            dse_ids - intake_ids
        )

        for transaction_id in missing_ids:

            issue(
                "MISSING_DSE_TRANSACTION",
                "An intake transaction has no corresponding DSE.",
                transaction_id,
                status=(
                    "INCOMPLETE"
                    if intake_scope_confirmed is True
                    else "UNDETERMINED"
                ),
            )

        for transaction_id in unmatched_ids:

            issue(
                "DSE_WITHOUT_INTAKE_RECORD",
                "A DSE transaction has no corresponding intake record.",
                transaction_id,
                status=(
                    "INCOMPLETE"
                    if intake_scope_confirmed is True
                    else "UNDETERMINED"
                ),
            )

        for transaction_id in sorted(
            intake_ids & dse_ids
        ):

            intake_matches = intake_index[
                transaction_id
            ]

            dse_matches = dse_index[
                transaction_id
            ]

            if (
                len(intake_matches) != 1
                or len(dse_matches) != 1
            ):

                unresolved_ids.append(
                    transaction_id
                )

                continue

            intake = intake_matches[0]
            transaction = dse_matches[0]

            matched_ids.append(
                transaction_id
            )

            if "parent_transaction_id" not in intake:

                issue(
                    "INTAKE_PARENT_IDENTIFIER_UNAVAILABLE",
                    "The intake parent transaction identifier is unavailable.",
                    transaction_id,
                    status="UNDETERMINED",
                )

            elif (
                intake["parent_transaction_id"]
                != transaction.get("parent_transaction_id")
            ):

                issue(
                    "PARENT_TRANSACTION_MISMATCH",
                    "Intake and DSE parent identifiers differ.",
                    transaction_id,
                )

            status = transaction.get(
                "transaction_status"
            )

            if status == "OPEN":

                open_ids.append(
                    transaction_id
                )

            elif status == "CLOSED":

                closed_ids.append(
                    transaction_id
                )

            else:

                unresolved_ids.append(
                    transaction_id
                )

    # --------------------------------------------------
    # Reconcile received, open and closed transactions.
    # --------------------------------------------------

    received_count = (
        len(intake_ids)
        if intake_available
        else None
    )

    open_count = (
        len(open_ids)
        if comparison_performed
        else None
    )

    closed_count = (
        len(closed_ids)
        if comparison_performed
        else None
    )

    balance_confirmed = None

    if comparison_performed:

        balance_confirmed = (
            received_count
            == open_count + closed_count
        )

        if not balance_confirmed:

            issue(
                "TRANSACTION_BALANCE_MISMATCH",
                "Received transactions do not reconcile with open and closed transactions.",
                status=(
                    "INCOMPLETE"
                    if intake_scope_confirmed is True
                    else "UNDETERMINED"
                ),
            )

    # --------------------------------------------------
    # Determine coverage status.
    # --------------------------------------------------

    statuses = {
        item["status"]
        for item in issues
    }

    if "INCOMPLETE" in statuses:

        coverage_status = "INCOMPLETE"

    elif "UNDETERMINED" in statuses:

        coverage_status = "UNDETERMINED"

    else:

        coverage_status = "COMPLETE"

    return {
        "validation_type": "DSE_COVERAGE",
        "coverage_status": coverage_status,
        "checked_at": timestamp(),

        "intake_register_id": intake_register_id,
        "intake_register_version": intake_register_version,
        "intake_scope_confirmed": (
            intake_scope_confirmed is True
        ),

        "comparison_performed": comparison_performed,

        "intake_record_count": (
            len(intake_records)
            if intake_available
            else None
        ),

        "dse_transaction_count": (
            len(dse_transactions)
            if dse_available
            else None
        ),

        "received_transaction_count": received_count,

        "matched_transaction_count": (
            len(matched_ids)
            if comparison_performed
            else None
        ),

        "open_transaction_count": open_count,
        "closed_transaction_count": closed_count,

        "transaction_balance_confirmed": (
            balance_confirmed
        ),

        "matched_transaction_ids": matched_ids,
        "open_transaction_ids": open_ids,
        "closed_transaction_ids": closed_ids,

        "missing_dse_transaction_ids": missing_ids,
        "unmatched_dse_transaction_ids": unmatched_ids,
        "unresolved_transaction_ids": unresolved_ids,

        "duplicate_intake_transaction_ids": (
            duplicate_intake_ids
        ),

        "duplicate_dse_transaction_ids": (
            duplicate_dse_ids
        ),

        "issue_count": len(issues),
        "issues": issues,

        "intake_source_independence_verified": False,
        "intake_source_authenticity_verified": False,
        "evidence_completeness_assessed": False,
        "cryptographic_integrity_assessed": False,
        "independent_validation_completed": False,
        "execution_authorized": False,
        "operational_use_authorized": False,

        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
    }
