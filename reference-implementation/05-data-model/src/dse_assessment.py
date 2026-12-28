"""Record DSE completeness assessments and preserve assessment evidence."""

from copy import deepcopy
from uuid import uuid4

from dse_record import timestamp

from dse_evidence_gap import (
    validate_transaction_structure,
    register_validation_findings,
)

from dse_completeness_validation import (
    validate_dse_completeness,
    schema_errors,
)


ASSESSMENT_STATUSES = frozenset({
    "COMPLETE",
    "INCOMPLETE",
    "UNDETERMINED",
})


def assess_dse_transaction(
    transaction,
    configuration=None,
    related_transactions=None,
    *,
    scenario="PROJECT_SAKURA",
    assessment_stage="POST_EXECUTION_BOUNDARY",
):

    validate_transaction_structure(transaction)

    original = deepcopy(transaction)

    validation_result = validate_dse_completeness(
        transaction=original,
        configuration=configuration,
        related_transactions=related_transactions,
        scenario=scenario,
        assessment_stage=assessment_stage,
    )

    status = validation_result.get(
        "completeness_status"
    )

    if status not in ASSESSMENT_STATUSES:
        raise ValueError(
            "Invalid completeness assessment status."
        )

    configuration_id = validation_result.get(
        "validation_configuration_id"
    )

    configuration_version = validation_result.get(
        "validation_configuration_version"
    )

    configuration_identified = all(
        isinstance(value, str) and value.strip()
        for value in (
            configuration_id,
            configuration_version,
        )
    )

    result = register_validation_findings(
        transaction=original,
        validation_result=validation_result,
    )

    open_gap_ids = [
        gap["gap_id"]
        for gap in result["evidence_gaps"]
        if gap["gap_status"] == "OPEN"
    ]

    final_status = status

    if (
        final_status == "COMPLETE"
        and open_gap_ids
    ):
        final_status = "UNDETERMINED"

    if not configuration_identified:
        if final_status == "COMPLETE":
            final_status = "UNDETERMINED"

    checked_at = validation_result["checked_at"]

    assessment_record = {
        "assessment_id": (
            f'{result["transaction_id"]}-ASSESS-'
            f'{uuid4().hex}'
        ),
        "transaction_id": result["transaction_id"],
        "assessment_type": "DSE_COMPLETENESS",
        "assessment_stage": assessment_stage,
        "scenario": scenario,
        "completeness_status": final_status,
        "checked_at": checked_at,
        "validation_configuration_id": (
            configuration_id
        ),
        "validation_configuration_version": (
            configuration_version
        ),
        "assessed_record_ids": [
            record["record_id"]
            for record in original["records"]
        ],
        "assessed_record_count": len(
            original["records"]
        ),
        "previous_assessment": deepcopy(
            original["evidence_completeness"]
        ),
        "previous_evidence_gaps": deepcopy(
            original["evidence_gaps"]
        ),
        "resulting_evidence_gaps": deepcopy(
            result["evidence_gaps"]
        ),
        "open_gap_ids": open_gap_ids,
        "open_gap_count": len(open_gap_ids),
        "validation_result": deepcopy(
            validation_result
        ),
        "transaction_assessment_updated": False,
        "assessment_record_persisted": False,
        "independent_validation_completed": False,
        "execution_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
    }

    # An unidentified configuration cannot support
    # a recorded transaction-level assessment.

    if configuration_identified:

        candidate = deepcopy(result)

        candidate["evidence_completeness"] = {
            "status": final_status,
            "checked_at": checked_at,
            "validation_configuration_id": (
                configuration_id
            ),
            "validation_configuration_version": (
                configuration_version
            ),
        }

        candidate["updated_at"] = timestamp()

        errors = schema_errors(candidate)

        if not errors:

            result = candidate

            assessment_record[
                "transaction_assessment_updated"
            ] = True

        else:

            assessment_record[
                "transaction_update_errors"
            ] = [
                {
                    "path": "/".join(
                        map(str, error.absolute_path)
                    ),
                    "validator": error.validator,
                }
                for error in errors
            ]

    # Preserve the original transaction if the
    # resulting transaction cannot satisfy its schema.

    final_errors = schema_errors(result)

    if final_errors:

        result = deepcopy(original)

        assessment_record[
            "transaction_assessment_updated"
        ] = False

        assessment_record[
            "transaction_update_errors"
        ] = [
            {
                "path": "/".join(
                    map(str, error.absolute_path)
                ),
                "validator": error.validator,
            }
            for error in final_errors
        ]

    assessment_record[
        "resulting_evidence_gaps"
    ] = deepcopy(result["evidence_gaps"])

    assessment_record["open_gap_ids"] = [
        gap["gap_id"]
        for gap in result["evidence_gaps"]
        if gap["gap_status"] == "OPEN"
    ]

    assessment_record["open_gap_count"] = len(
        assessment_record["open_gap_ids"]
    )

    assessment_record[
        "resulting_assessment"
    ] = deepcopy(
        result["evidence_completeness"]
    )

    return {
        "transaction_id": result["transaction_id"],
        "transaction": result,
        "assessment_record": assessment_record,
        "execution_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": (
            "REFERENCE_IMPLEMENTATION"
        ),
    }
