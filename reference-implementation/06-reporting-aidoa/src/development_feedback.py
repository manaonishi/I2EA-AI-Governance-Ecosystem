"""D-3 development feedback for the I2EA reference implementation."""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4


FEEDBACK_TARGETS = {
    "AI_MODEL",
    "EVALUATION_METHOD",
    "EVALUATION_THRESHOLD",
    "POLICY",
    "AUTHORITY",
    "BUSINESS_PROCESS",
    "USER_TRAINING",
    "EXECUTION_CONTROL",
    "EVIDENCE_MANAGEMENT",
}


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def now():
    return datetime.now(timezone.utc).isoformat()


def build_development_feedback(
    periodic_report,
    expedited_reports=None,
    *,
    thresholds=None,
    feedback_configuration_id="DF-CONF-PS-001",
    feedback_configuration_version="0.1",
):
    """Generate review candidates from supplied reporting evidence.

    Thresholds are explicit review triggers, not approved safety limits.
    Feedback candidates do not establish causes or authorize changes.
    """

    periodic_report = deepcopy(periodic_report)
    expedited_reports = deepcopy(expedited_reports or [])
    thresholds = deepcopy(thresholds or {})

    if periodic_report.get("report_type") != "PERIODIC_REPORT":
        raise ValueError("A D-4 periodic report is required.")

    if periodic_report.get("operational_use_authorized") is not False:
        raise ValueError("Report is outside reference scope.")

    periodic_report_id = periodic_report.get("report_id")

    if not identifier(periodic_report_id):
        raise ValueError("Missing periodic report identifier.")

    if not identifier(feedback_configuration_id):
        raise ValueError("Missing feedback configuration identifier.")

    if not identifier(feedback_configuration_version):
        raise ValueError("Missing feedback configuration version.")

    supported_thresholds = {
        "black_evaluation_count",
        "gray_evaluation_count",
        "evaluation_error_count",
        "stop_disposition_count",
        "open_gap_count",
    }

    if not isinstance(thresholds, dict):
        raise ValueError("Thresholds must be a dictionary.")

    if set(thresholds) - supported_thresholds:
        raise ValueError("Unsupported feedback threshold.")

    for value in thresholds.values():
        if type(value) is not int or value < 1:
            raise ValueError(
                "Feedback thresholds must be positive integers."
            )

    candidates = []
    findings = []
    source_report_ids = {periodic_report_id}

    def count(distribution, key):
        value = distribution.get(key, 0)

        if type(value) is not int or value < 0:
            raise ValueError("Invalid reporting count.")

        return value

    def add_candidate(
        trigger,
        observation,
        targets,
        source_ids,
        *,
        event_id=None,
        observed_count=None,
        threshold=None,
    ):
        if not set(targets).issubset(FEEDBACK_TARGETS):
            raise ValueError("Unsupported feedback target.")

        candidates.append({
            "feedback_candidate_id": "DFC-" + uuid4().hex,
            "trigger": trigger,
            "observation": observation,
            "observed_count": observed_count,
            "review_trigger_threshold": threshold,
            "event_id": event_id,
            "candidate_review_targets": list(targets),
            "source_report_ids": sorted(set(source_ids)),
            "cause_assessment_status": "NOT_ASSESSED",
            "confirmed_cause": None,
            "recommended_change": None,
            "review_status": "PENDING",
            "human_review_required": True,
            "change_approved": False,
            "change_implemented": False,
        })

    def check_threshold(key, observed, observation, targets):
        if key not in thresholds:
            findings.append({
                "code": "REVIEW_THRESHOLD_NOT_CONFIGURED",
                "metric": key,
                "observed_count": observed,
            })
            return

        threshold = thresholds[key]

        if observed >= threshold:
            add_candidate(
                key.upper(),
                observation,
                targets,
                [periodic_report_id],
                observed_count=observed,
                threshold=threshold,
            )

    evaluation = periodic_report["evaluation_summary"]
    execution = periodic_report["execution_summary"]
    evidence = periodic_report["evidence_summary"]

    black_count = count(
        evaluation["state_counts"], "BLACK"
    )

    gray_count = count(
        evaluation["state_counts"], "GRAY"
    )

    error_count = count(
        evaluation["status_counts"], "EVALUATION_ERROR"
    )

    stop_count = count(
        execution["disposition_counts"], "STOP"
    )

    gap_count = sum(
        count(evidence["open_gap_type_counts"], key)
        for key in evidence["open_gap_type_counts"]
    )

    check_threshold(
        "black_evaluation_count",
        black_count,
        (
            "Repeated Black evaluations warrant contextual review. "
            "Possible explanations include correct enforcement, "
            "policy suitability, evaluation error, improved detection, "
            "business process changes, or user training needs."
        ),
        [
            "POLICY",
            "EVALUATION_METHOD",
            "EVALUATION_THRESHOLD",
            "AI_MODEL",
            "AUTHORITY",
            "BUSINESS_PROCESS",
            "USER_TRAINING",
        ],
    )

    check_threshold(
        "gray_evaluation_count",
        gray_count,
        (
            "Repeated Gray evaluations warrant review of "
            "evaluation capability, evidence availability, "
            "policy clarity, and business processes."
        ),
        [
            "EVALUATION_METHOD",
            "EVALUATION_THRESHOLD",
            "AI_MODEL",
            "POLICY",
            "EVIDENCE_MANAGEMENT",
            "BUSINESS_PROCESS",
        ],
    )

    check_threshold(
        "evaluation_error_count",
        error_count,
        "Evaluation errors warrant investigation.",
        [
            "AI_MODEL",
            "EVALUATION_METHOD",
            "EVIDENCE_MANAGEMENT",
        ],
    )

    check_threshold(
        "stop_disposition_count",
        stop_count,
        (
            "Repeated STOP dispositions warrant review. "
            "A STOP disposition alone does not establish "
            "execution control failure."
        ),
        [
            "EXECUTION_CONTROL",
            "AUTHORITY",
            "BUSINESS_PROCESS",
            "EVALUATION_METHOD",
        ],
    )

    check_threshold(
        "open_gap_count",
        gap_count,
        "Unresolved evidence gaps warrant investigation.",
        [
            "EVIDENCE_MANAGEMENT",
            "BUSINESS_PROCESS",
        ],
    )

    if periodic_report.get("findings"):
        add_candidate(
            "PERIODIC_REPORT_FINDINGS",
            "Reporting findings require review of evidence and coverage.",
            [
                "EVIDENCE_MANAGEMENT",
                "BUSINESS_PROCESS",
            ],
            [periodic_report_id],
        )

    # Select the latest supplied report version for each event.
    # Earlier versions remain available as source references.

    event_reports = {}

    for report in expedited_reports:
        if report.get("report_type") != "EXPEDITED_REPORT":
            raise ValueError("Unsupported expedited report type.")

        if report.get("operational_use_authorized") is not False:
            raise ValueError("Report is outside reference scope.")

        report_id = report.get("report_id")
        event_id = report.get("event_id")
        transaction_id = report.get("transaction_id")
        version = report.get("report_version")

        if not all(identifier(value) for value in (
            report_id, event_id, transaction_id
        )):
            raise ValueError("Missing expedited report identity.")

        if report_id in source_report_ids:
            raise ValueError("Duplicate report identifier.")

        if type(version) is not int or version < 1:
            raise ValueError("Invalid expedited report version.")

        if report.get("reportability_status") not in (
            "REPORTABLE",
            "NOT_REPORTABLE",
            "UNDETERMINED",
        ):
            raise ValueError("Invalid reportability status.")

        source_report_ids.add(report_id)

        group = event_reports.setdefault(event_id, [])

        if any(
            item["report_version"] == version
            for item in group
        ):
            raise ValueError("Duplicate event report version.")

        if any(
            item["transaction_id"] != transaction_id
            for item in group
        ):
            raise ValueError("Event transaction mismatch.")

        group.append(report)

    for event_id, reports in sorted(event_reports.items()):
        reports.sort(key=lambda item: item["report_version"])

        latest = reports[-1]
        status = latest["reportability_status"]
        references = [item["report_id"] for item in reports]

        if status == "REPORTABLE":
            add_candidate(
                "REPORTABLE_EVENT",
                (
                    "A reportable event warrants investigation. "
                    "Reporting significance does not establish cause."
                ),
                sorted(FEEDBACK_TARGETS),
                references,
                event_id=event_id,
            )

        elif status == "UNDETERMINED":
            add_candidate(
                "UNDETERMINED_EVENT",
                (
                    "Reporting significance remains unresolved. "
                    "Further evidence and assessment are required."
                ),
                [
                    "EVIDENCE_MANAGEMENT",
                    "EVALUATION_METHOD",
                    "BUSINESS_PROCESS",
                ],
                references,
                event_id=event_id,
            )

        elif latest.get("unresolved_information"):
            add_candidate(
                "UNRESOLVED_EVENT_INFORMATION",
                (
                    "Unresolved information remains despite "
                    "the recorded non-reportable assessment."
                ),
                [
                    "EVIDENCE_MANAGEMENT",
                    "BUSINESS_PROCESS",
                ],
                references,
                event_id=event_id,
            )

    return {
        "feedback_id": "D3-" + uuid4().hex,
        "feedback_type": "DEVELOPMENT_FEEDBACK",
        "feedback_component": "D-3",
        "generated_at": now(),

        "feedback_configuration_id":
            feedback_configuration_id,
        "feedback_configuration_version":
            feedback_configuration_version,

        "source_periodic_report_id": periodic_report_id,
        "source_report_ids": sorted(source_report_ids),
        "source_period": periodic_report.get("period"),

        "review_trigger_thresholds": thresholds,

        "observed_metrics": {
            "black_evaluation_count": black_count,
            "gray_evaluation_count": gray_count,
            "evaluation_error_count": error_count,
            "stop_disposition_count": stop_count,
            "open_gap_count": gap_count,
            "supplied_expedited_event_count": len(event_reports),
        },

        "candidate_count": len(candidates),
        "feedback_candidates": candidates,
        "findings": findings,

        "assurance_limitations": [
            "Feedback is based on supplied reporting evidence.",
            "Reporting evidence is not independently authenticated.",
            "Review thresholds are not approved safety limits.",
            "Absolute counts do not establish incidence rates.",
            "Single-period counts do not establish temporal trends.",
            "Evaluation states do not establish evaluation correctness.",
            "Reportability does not establish event causality.",
            "The latest supplied event report may not be the latest actual report.",
            "Expedited report history is not independently verified.",
            "Candidate targets require investigation and human review.",
        ],

        "review_status": "PENDING",
        "human_review_required": True,
        "cause_assessment_completed": False,
        "feedback_history_persisted": False,
        "change_approved": False,
        "change_implemented": False,
        "automatic_policy_modification": False,
        "automatic_threshold_modification": False,
        "automatic_model_modification": False,
        "independent_validation_completed": False,
        "execution_authorized": False,
        "external_reporting_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": "REFERENCE_IMPLEMENTATION",
    }
