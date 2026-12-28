"""Verify the identity of the evaluated execution request."""

import re


REQUIRED_FIELDS = (
    "transaction_id",
    "employee_id",
    "ai_system_id",
    "model_id",
    "model_version",
    "device_id",
    "activity",
    "project_id",
    "folder_id",
    "document_id",
    "document_version",
    "artifact_sha256",
    "business_partner_id",
    "contact_id",
    "recipient_email",
)


def verify_execution_context(
    evaluated_context,
    execution_context,
):

    results = []

    if (
        not isinstance(evaluated_context, dict)
        or not isinstance(execution_context, dict)
    ):
        return {
            "disposition": "HOLD",
            "verification_status": "UNVERIFIED",
            "rationale":
                "Required execution context is unavailable.",
            "field_results": [],
        }

    for field in REQUIRED_FIELDS:

        expected = evaluated_context.get(field)
        actual = execution_context.get(field)

        if (
            not isinstance(expected, str)
            or not expected.strip()
            or not isinstance(actual, str)
            or not actual.strip()
        ):
            status = "UNVERIFIED"

        elif field == "artifact_sha256" and (
            re.fullmatch(r"[0-9a-f]{64}", expected) is None
            or re.fullmatch(r"[0-9a-f]{64}", actual) is None
        ):
            status = "UNVERIFIED"

        elif expected != actual:
            status = "FAIL"

        else:
            status = "PASS"

        results.append({
            "field": field,
            "evaluated_value": expected,
            "execution_value": actual,
            "status": status,
        })

    if any(
        item["status"] == "FAIL"
        for item in results
    ):
        disposition = "DENY"
        verification_status = "FAILED"
        rationale = (
            "The execution context differs from "
            "the evaluated request."
        )

    elif any(
        item["status"] == "UNVERIFIED"
        for item in results
    ):
        disposition = "HOLD"
        verification_status = "UNVERIFIED"
        rationale = (
            "The identity of the execution request "
            "cannot be fully verified."
        )

    else:
        disposition = "CONTINUE"
        verification_status = "VERIFIED"
        rationale = (
            "The execution context matches "
            "the evaluated request."
        )

    return {
        "disposition": disposition,
        "verification_status": verification_status,
        "rationale": rationale,
        "field_results": results,
    }
