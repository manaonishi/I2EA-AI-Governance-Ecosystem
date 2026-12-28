"""D-5 expedited reporting for the I2EA reference implementation."""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4


CANDIDATE_SOURCES = {
    "MACHINE_VIGILANCE",
    "HUMAN_VIGILANCE",
    "EXECUTION_BOUNDARY",
    "DSE_VALIDATION",
    "EXTERNAL_EVENT_INFORMATION",
}

ASSESSMENT_STATES = {
    "CONFIRMED",
    "NOT_CONFIRMED",
    "UNDETERMINED",
    "NOT_ASSESSED",
}


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string.")

    result = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if result.tzinfo is None:
        raise ValueError("Timestamp must include a timezone.")

    return result.astimezone(timezone.utc)


def now():
    return datetime.now(timezone.utc).isoformat()


def build_expedited_report(
    transaction,
    event,
    criteria,
    assessment=None,
    *,
    previous_reports=None,
    reporting_configuration_id="RPT-CONF-PS-001",
    reporting_configuration_version="0.1",
):
    """Prepare a provisional D-5 report for human review.

    Reporting criteria and assessment results are supplied explicitly.
    No regulatory criteria or reporting deadlines are inferred.
    """

    transaction = deepcopy(transaction)
    event = deepcopy(event)
    criteria = deepcopy(criteria)
    assessment = deepcopy(assessment)
    history = deepcopy(previous_reports or [])

    transaction_id = transaction["transaction_id"]

    if not identifier(transaction_id):
        raise ValueError("Missing transaction identifier.")

    if transaction.get("operational_use_authorized") is not False:
        raise ValueError("Transaction is outside reference scope.")

    if event.get("transaction_id") != transaction_id:
        raise ValueError("Event transaction mismatch.")

    event_id = event.get("event_id")

    if not identifier(event_id):
        raise ValueError("Missing event identifier.")

    if event.get("source") not in CANDIDATE_SOURCES:
        raise ValueError("Unsupported candidate event source.")

    detected_at = timestamp(event["detected_at"])

    record_index = {}

    for record in transaction["records"]:
        record_id = record["record_id"]

        if record_id in record_index:
            raise ValueError("Duplicate evidence identifier.")

        if record["transaction_id"] != transaction_id:
            raise ValueError("Evidence transaction mismatch.")

        record_index[record_id] = record

    unresolved = []

    def add_unresolved(code):
        if code not in unresolved:
            unresolved.append(code)

    def valid_references(references):
        return (
            isinstance(references, list)
            and bool(references)
            and all(
                identifier(ref) and ref in record_index
                for ref in references
            )
        )

    event_references = event.get("evidence_record_references", [])

    if not valid_references(event_references):
        add_unresolved("EVENT_EVIDENCE_UNVERIFIED")

    if not identifier(event.get("description")):
        add_unresolved("EVENT_DESCRIPTION_MISSING")

    criteria_id = criteria.get("criteria_id")
    criteria_version = criteria.get("criteria_version")

    if not identifier(criteria_id):
        raise ValueError("Missing reporting criteria identifier.")

    if not identifier(criteria_version):
        raise ValueError("Missing reporting criteria version.")

    if criteria.get("operational_use_authorized") is not False:
        raise ValueError("Criteria are outside reference scope.")

    requirements = criteria.get("required_conditions")

    if (
        not isinstance(requirements, list)
        or not requirements
        or not all(identifier(item) for item in requirements)
        or len(set(requirements)) != len(requirements)
    ):
        raise ValueError("Invalid reporting criteria conditions.")

    responsible_authority = criteria.get("responsible_authority")
    escalation_authority = criteria.get("escalation_authority")

    if not identifier(responsible_authority):
        add_unresolved("RESPONSIBLE_AUTHORITY_UNDEFINED")

    if not identifier(escalation_authority):
        add_unresolved("ESCALATION_AUTHORITY_UNDEFINED")

    status = "UNDETERMINED"
    assessment_references = []
    assessed_at = None
    assessment_valid = False

    if assessment is None:
        add_unresolved("SIGNIFICANCE_ASSESSMENT_MISSING")

    else:
        if assessment.get("event_id") != event_id:
            raise ValueError("Assessment event mismatch.")

        if assessment.get("transaction_id") != transaction_id:
            raise ValueError("Assessment transaction mismatch.")

        if (
            assessment.get("criteria_id") != criteria_id
            or assessment.get("criteria_version") != criteria_version
        ):
            raise ValueError("Assessment criteria version mismatch.")

        for field in (
            "assessment_id",
            "assessment_source",
            "rationale",
        ):
            if not identifier(assessment.get(field)):
                add_unresolved(
                    "ASSESSMENT_METADATA_MISSING:" + field
                )

        try:
            assessed_at = timestamp(assessment["assessed_at"])

            if assessed_at < detected_at:
                add_unresolved("ASSESSMENT_PRECEDES_DETECTION")

        except (KeyError, TypeError, ValueError):
            add_unresolved("ASSESSMENT_TIMESTAMP_INVALID")

        assessment_references = assessment.get(
            "evidence_record_references", []
        )

        if not valid_references(assessment_references):
            add_unresolved("ASSESSMENT_EVIDENCE_UNVERIFIED")

        applicability = assessment.get(
            "criteria_applicability", "UNDETERMINED"
        )

        states = assessment.get("condition_states", {})

        if not isinstance(states, dict):
            raise ValueError("Condition states must be a dictionary.")

        if set(states) - set(requirements):
            raise ValueError("Unknown reporting criterion condition.")

        if any(
            not isinstance(value, str)
            or value not in ASSESSMENT_STATES
            for value in states.values()
        ):
            raise ValueError("Unsupported condition assessment state.")

        assessment_valid = not unresolved

        if assessment_valid:
            if applicability == "NOT_APPLICABLE":
                status = "NOT_REPORTABLE"

            elif applicability == "APPLICABLE":
                values = [
                    states.get(item, "NOT_ASSESSED")
                    for item in requirements
                ]

                if all(value == "CONFIRMED" for value in values):
                    status = "REPORTABLE"

                elif (
                    all(
                        value in ("CONFIRMED", "NOT_CONFIRMED")
                        for value in values
                    )
                    and "NOT_CONFIRMED" in values
                ):
                    status = "NOT_REPORTABLE"

                else:
                    add_unresolved(
                        "REPORTING_CONDITIONS_UNDETERMINED"
                    )

            else:
                add_unresolved("CRITERIA_APPLICABILITY_UNDETERMINED")

    deadline = event.get("applicable_reporting_deadline")
    deadline_status = "UNDETERMINED"

    if deadline is not None:
        try:
            deadline = timestamp(deadline).isoformat()
            deadline_status = "SUPPLIED_NOT_VERIFIED"

        except (TypeError, ValueError):
            deadline = None
            add_unresolved("REPORTING_DEADLINE_INVALID")

    elif status == "NOT_REPORTABLE":
        deadline_status = "NOT_APPLICABLE"

    else:
        add_unresolved("REPORTING_DEADLINE_UNDETERMINED")

    previous_report_id = None
    report_version = 1
    previous_ids = set()

    for expected_version, previous in enumerate(history, start=1):
        if (
            previous.get("event_id") != event_id
            or previous.get("transaction_id") != transaction_id
        ):
            raise ValueError("Report history event mismatch.")

        if previous.get("report_version") != expected_version:
            raise ValueError("Invalid report version sequence.")

        if previous.get("previous_report_id") != previous_report_id:
            raise ValueError("Broken report history linkage.")

        report_id = previous.get("report_id")

        if not identifier(report_id) or report_id in previous_ids:
            raise ValueError("Invalid historical report identifier.")

        if timestamp(previous["event_detected_at"]) != detected_at:
            raise ValueError("Original detection timestamp changed.")

        previous_ids.add(report_id)
        previous_report_id = report_id
        report_version = expected_version + 1

    evidence_references = sorted({
        ref
        for references in (event_references, assessment_references)
        if isinstance(references, list)
        for ref in references
        if identifier(ref) and ref in record_index
    })

    return {
        "report_id": "D5-" + uuid4().hex,
        "report_type": "EXPEDITED_REPORT",
        "reporting_component": "D-5",
        "report_version": report_version,
        "previous_report_id": previous_report_id,
        "report_stage": (
            "INITIAL" if report_version == 1 else "FOLLOW_UP"
        ),
        "generated_at": now(),

        "transaction_id": transaction_id,
        "event_id": event_id,
        "event_source": event["source"],
        "event_detected_at": detected_at.isoformat(),
        "event_information": event,

        "reporting_configuration_id":
            reporting_configuration_id,
        "reporting_configuration_version":
            reporting_configuration_version,

        "criteria_id": criteria_id,
        "criteria_version": criteria_version,
        "reporting_criteria": criteria,

        "reportability_status": status,
        "significance_assessment": assessment,
        "assessment_metadata_and_references_valid":
            assessment_valid,
        "assessed_at": (
            assessed_at.isoformat() if assessed_at else None
        ),

        "applicable_reporting_deadline": deadline,
        "deadline_status": deadline_status,
        "responsible_authority": responsible_authority,
        "escalation_authority": escalation_authority,

        "evidence_record_references": evidence_references,
        "unresolved_information": unresolved,

        "human_review_required": True,
        "escalation_required": (
            status != "NOT_REPORTABLE" or bool(unresolved)
        ),
        "escalation_performed": False,

        "review_status": "PENDING",
        "event_status": "OPEN",
        "submission_status": "NOT_SUBMITTED",

        "include_in_periodic_reporting": True,
        "previous_report_ids": [
            item["report_id"] for item in history
        ],

        "assurance_limitations": [
            "Reporting criteria are supplied reference criteria.",
            "Assessment assertions are not independently verified.",
            "Evidence reference checks do not establish evidence correctness.",
            "Reporting deadlines are not independently calculated or verified.",
            "Report history linkage is not authenticated.",
            "No external report has been submitted.",
        ],

        "report_history_persisted": False,
        "independent_validation_completed": False,
        "configuration_approval_completed": False,
        "execution_authorized": False,
        "stop_authorized": False,
        "external_reporting_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": "REFERENCE_IMPLEMENTATION",
    }
