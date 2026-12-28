"""D-4 periodic reporting for the I2EA reference implementation."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string.")

    result = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if result.tzinfo is None:
        raise ValueError("Timestamp must include a timezone.")

    return result.astimezone(timezone.utc)


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def distribution(values):
    return dict(sorted(Counter(
        value if identifier(value) else "UNDETERMINED"
        for value in values
    ).items()))


def current_records(transaction):
    records = transaction["records"]
    superseded = {
        row["supersedes_record_id"]
        for row in records
        if row.get("supersedes_record_id")
    }

    return [
        row for row in records
        if row["record_id"] not in superseded
    ]


def build_periodic_report(
    transactions,
    mapping_results,
    period_start,
    period_end,
    *,
    reporting_configuration_id="RPT-CONF-PS-001",
    reporting_configuration_version="0.1",
    intake_coverage=None,
    expedited_reports=None,
):
    """Aggregate supplied evidence without authorizing external reporting.

    Period boundaries use [start, end).
    Transaction snapshots must represent the reporting cutoff.
    Mapping results must be selected explicitly by the caller.
    """

    start = timestamp(period_start)
    end = timestamp(period_end)

    if start >= end:
        raise ValueError("Invalid reporting period.")

    if not isinstance(transactions, list):
        raise ValueError("Transactions must be a list.")

    if not isinstance(mapping_results, list):
        raise ValueError("Mapping results must be a list.")

    transaction_index = {}
    record_index = {}
    period_records = defaultdict(list)
    findings = []

    opening_ids = set()
    received_ids = set()
    open_ids = set()
    closed_ids = set()
    closed_during_period_ids = set()
    unresolved_ids = set()

    completeness = []
    transaction_states = []
    gap_types = []

    def finding(code, **details):
        findings.append({"code": code, **details})

    for transaction in transactions:
        transaction_id = transaction["transaction_id"]

        if not identifier(transaction_id):
            raise ValueError("Missing transaction identifier.")

        if transaction_id in transaction_index:
            raise ValueError("Duplicate transaction snapshot.")

        if transaction.get("operational_use_authorized") is not False:
            raise ValueError("Transaction is outside reference scope.")

        created = timestamp(transaction["created_at"])
        updated = timestamp(transaction["updated_at"])

        if updated < created:
            raise ValueError("Invalid transaction chronology.")

        if created >= end or updated >= end:
            raise ValueError(
                "Transaction snapshot is outside the reporting cutoff."
            )

        transaction_index[transaction_id] = transaction

        state = transaction["transaction_status"]

        if state not in ("OPEN", "CLOSED"):
            raise ValueError("Unsupported transaction status.")

        if start <= created < end:
            received_ids.add(transaction_id)
        elif state == "OPEN" or updated >= start:
            opening_ids.add(transaction_id)

        if state == "OPEN":
            open_ids.add(transaction_id)
        else:
            closed_ids.add(transaction_id)

            if start <= updated < end:
                closed_during_period_ids.add(transaction_id)

        transaction_states.append(state)

        assessment = transaction.get("evidence_completeness", {})
        completeness_state = assessment.get("status", "NOT_ASSESSED")
        completeness.append(completeness_state)

        if completeness_state != "COMPLETE":
            unresolved_ids.add(transaction_id)

        for gap in transaction.get("evidence_gaps", []):
            if gap.get("status") == "OPEN":
                unresolved_ids.add(transaction_id)
                gap_types.append(gap.get("gap_type"))

        if state == "OPEN":
            unresolved_ids.add(transaction_id)

        for record in current_records(transaction):
            record_id = record["record_id"]

            if record_id in record_index:
                raise ValueError("Duplicate evidence record identifier.")

            if record["transaction_id"] != transaction_id:
                raise ValueError("Evidence transaction mismatch.")

            recorded = timestamp(record["recorded_at"])

            if recorded >= end:
                raise ValueError("Evidence is later than reporting cutoff.")

            record_index[record_id] = record

            if start <= recorded < end:
                period_records[record["evidence_category"]].append(record)

    def payload_distribution(category, field):
        return distribution(
            row["payload"].get(field)
            for row in period_records[category]
        )

    def native_occurrences(category, field):
        occurrences = set()

        for row in period_records[category]:
            value = row["payload"].get(field)

            if not identifier(value):
                finding(
                    "MISSING_OCCURRENCE_IDENTIFIER",
                    record_id=row["record_id"],
                    field=field,
                )
                continue

            key = (row["transaction_id"], value)

            if key in occurrences:
                raise ValueError(
                    "Duplicate native occurrence in current evidence."
                )

            occurrences.add(key)

        return len(occurrences)

    evaluation_count = native_occurrences(
        "EVALUATION", "evaluation_id"
    )

    execution_count = native_occurrences(
        "EXECUTION", "execution_id"
    )

    mapping_ids = set()
    mapped_transactions = set()
    versions = set()
    mapping_states = []
    classification_occurrences = defaultdict(set)
    classification_codes = defaultdict(set)
    event_ids = set()
    mapping_references = []

    for result in mapping_results:
        transaction_id = result["transaction_id"]

        if transaction_id not in transaction_index:
            raise ValueError("Mapping transaction is outside report scope.")

        if transaction_id in mapped_transactions:
            raise ValueError(
                "Select one mapping result per transaction."
            )

        if result.get("operational_use_authorized") is not False:
            raise ValueError("Mapping is outside reference scope.")

        mapped_transactions.add(transaction_id)

        transaction = transaction_index[transaction_id]

        source_ids = {
            row["record_id"]
            for row in transaction["records"]
        }

        if set(result["source_record_ids"]) != source_ids:
            raise ValueError("Mapping evidence scope mismatch.")

        versions.add((
            result["dictionary_id"],
            result["dictionary_version"],
            result["mapping_configuration_id"],
            result["mapping_configuration_version"],
        ))

        for row in result["mappings"]:
            mapping_id = row["mapping_id"]

            if not identifier(mapping_id) or mapping_id in mapping_ids:
                raise ValueError("Invalid or duplicate mapping identifier.")

            if row["transaction_id"] != transaction_id:
                raise ValueError("Mapping transaction mismatch.")

            mapping_ids.add(mapping_id)
            mapping_states.append(row["mapping_status"])

            mapping_references.append({
                "transaction_id": transaction_id,
                "mapping_id": mapping_id,
                "mapping_rule_id": row["mapping_rule_id"],
                "evidence_record_references":
                    row["evidence_record_references"],
            })

            if row["mapping_status"] != "MAPPED":
                continue

            axis = row["classification_axis"]
            code = row["classification_code"]
            occurrence = row["occurrence_id"]
            references = row["evidence_record_references"]

            if axis not in ("ACT", "RSK", "EVL", "EXC", "VIG"):
                raise ValueError("Unsupported classification axis.")

            if not identifier(code) or not identifier(occurrence):
                raise ValueError("Mapped classification lacks identity.")

            if not references or any(
                ref not in record_index
                or record_index[ref]["transaction_id"] != transaction_id
                for ref in references
            ):
                raise ValueError("Invalid mapping evidence reference.")

            if axis == "VIG":
                event_id = row.get("event_id")

                if not identifier(event_id):
                    raise ValueError("Vigilance event lacks identity.")

                event_ids.add(event_id)
                key = event_id

            elif axis == "RSK":
                key = (transaction_id, code)

            else:
                key = (transaction_id, occurrence)

            classification_occurrences[axis].add(key)
            classification_codes[axis].add((code, key))

    if len(versions) > 1:
        raise ValueError(
            "Different dictionary or mapping versions must be reported separately."
        )

    missing_mapping_ids = (
        set(transaction_index) - mapped_transactions
    )

    if missing_mapping_ids:
        finding(
            "MAPPING_RESULTS_MISSING",
            transaction_ids=sorted(missing_mapping_ids),
        )

    if intake_coverage is None:
        finding("INDEPENDENT_INTAKE_COVERAGE_NOT_AVAILABLE")

    # A snapshot balance is not independent intake reconciliation.
    supplied_balance = (
        len(transaction_index) == len(open_ids) + len(closed_ids)
    )

    estimated_period_balance = (
        len(opening_ids) + len(received_ids)
        == len(closed_during_period_ids) + len(open_ids)
    )

    if not estimated_period_balance:
        finding("ESTIMATED_PERIOD_BALANCE_MISMATCH")

    # D-5 expedited reporting aggregation.

    expedited_input_supplied = expedited_reports is not None

    if expedited_reports is None:
        expedited_reports = []

    if not isinstance(expedited_reports, list):
        raise ValueError("Expedited reports must be a list.")

    expedited_report_ids = set()
    expedited_groups = defaultdict(list)
    period_expedited_report_ids = set()

    for report in expedited_reports:
        if report.get("report_type") != "EXPEDITED_REPORT":
            raise ValueError("Invalid expedited report type.")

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

        if report_id in expedited_report_ids:
            raise ValueError("Duplicate expedited report identifier.")

        if type(version) is not int or version < 1:
            raise ValueError("Invalid expedited report version.")

        if report.get("reportability_status") not in (
            "REPORTABLE",
            "NOT_REPORTABLE",
            "UNDETERMINED",
        ):
            raise ValueError("Invalid reportability status.")

        generated = timestamp(report["generated_at"])
        detected = timestamp(report["event_detected_at"])

        if detected > generated:
            raise ValueError("Event detection follows report generation.")

        expedited_report_ids.add(report_id)

        if generated >= end:
            continue

        if transaction_id not in transaction_index:
            finding(
                "EXPEDITED_REPORT_TRANSACTION_NOT_SUPPLIED",
                report_id=report_id,
                transaction_id=transaction_id,
            )

        expedited_groups[event_id].append(report)

        if start <= generated < end:
            period_expedited_report_ids.add(report_id)

    expedited_event_rows = []
    newly_detected_event_ids = set()
    carried_forward_event_ids = set()

    for event_id, reports in sorted(expedited_groups.items()):
        reports.sort(key=lambda row: row["report_version"])

        latest = reports[-1]
        transaction_id = latest["transaction_id"]
        detected = timestamp(latest["event_detected_at"])

        versions_seen = set()
        history_complete = True
        previous_id = None

        for expected_version, report in enumerate(reports, start=1):
            version = report["report_version"]

            if version in versions_seen:
                raise ValueError("Duplicate event report version.")

            versions_seen.add(version)

            if report["transaction_id"] != transaction_id:
                raise ValueError("Event transaction mismatch.")

            if timestamp(report["event_detected_at"]) != detected:
                raise ValueError("Event detection timestamp changed.")

            if (
                version != expected_version
                or report.get("previous_report_id") != previous_id
            ):
                history_complete = False

            previous_id = report["report_id"]

        if not history_complete:
            finding(
                "EXPEDITED_REPORT_HISTORY_INCOMPLETE",
                event_id=event_id,
            )

        period_report_ids = [
            report["report_id"]
            for report in reports
            if report["report_id"] in period_expedited_report_ids
        ]

        if start <= detected < end:
            newly_detected_event_ids.add(event_id)

        elif detected < start and (
            period_report_ids
            or latest.get("event_status") != "CLOSED"
        ):
            carried_forward_event_ids.add(event_id)

        else:
            continue

        expedited_event_rows.append({
            "event_id": event_id,
            "transaction_id": transaction_id,
            "event_detected_at": detected.isoformat(),
            "latest_report_id": latest["report_id"],
            "latest_report_version": latest["report_version"],
            "reportability_status":
                latest["reportability_status"],
            "event_status":
                latest.get("event_status", "UNDETERMINED"),
            "review_status":
                latest.get("review_status", "UNDETERMINED"),
            "unresolved_information":
                latest.get("unresolved_information", []),
            "source_report_ids": [
                report["report_id"] for report in reports
            ],
            "period_report_ids": period_report_ids,
            "supplied_history_linkage_complete":
                history_complete,
        })

    expedited_reporting_summary = {
        "input_status": (
            "SUPPLIED"
            if expedited_input_supplied
            else "NOT_SUPPLIED"
        ),
        "scope": "SUPPLIED_REPORT_HISTORY_AT_CUTOFF",
        "supplied_report_count": len(expedited_report_ids),
        "reports_generated_during_period_count":
            len(period_expedited_report_ids),
        "unique_event_count": len(expedited_event_rows),
        "newly_detected_event_count":
            len(newly_detected_event_ids),
        "carried_forward_event_count":
            len(carried_forward_event_ids),
        "reportability_status_counts": distribution(
            row["reportability_status"]
            for row in expedited_event_rows
        ),
        "event_status_counts": distribution(
            row["event_status"]
            for row in expedited_event_rows
        ),
        "source_report_ids": sorted(expedited_report_ids),
        "period_report_ids": sorted(period_expedited_report_ids),
        "events": expedited_event_rows,
        "independent_report_coverage_verified": False,
        "report_history_authenticity_verified": False,
    }    
    
    axis_summary = {}

    for axis in ("ACT", "RSK", "EVL", "EXC", "VIG"):
        axis_summary[axis] = {
            "unique_occurrence_count":
                len(classification_occurrences[axis]),
            "code_counts": dict(sorted(Counter(
                code for code, _ in classification_codes[axis]
            ).items())),
        }

    return {
        "report_id": "D4-" + uuid4().hex,
        "report_type": "PERIODIC_REPORT",
        "reporting_component": "D-4",
        "generated_at": now(),

        "reporting_configuration_id":
            reporting_configuration_id,
        "reporting_configuration_version":
            reporting_configuration_version,

        "period": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "timezone": "UTC",
            "end_inclusive": False,
        },

        "transaction_summary": {
            "supplied_transaction_count": len(transaction_index),
            "received_during_period_count": len(received_ids),
            "open_at_cutoff_count": len(open_ids),
            "closed_at_cutoff_count": len(closed_ids),
            "estimated_opening_count": len(opening_ids),
            "estimated_period_closure_count":
                len(closed_during_period_ids),
            "status_counts": distribution(transaction_states),
            "open_transaction_ids": sorted(open_ids),
            "unresolved_transaction_ids": sorted(unresolved_ids),
        },

        "reconciliation": {
            "supplied_snapshot_balance_confirmed": supplied_balance,
            "estimated_period_balance_confirmed":
                estimated_period_balance,
            "historical_period_balance_verified": False,
            "independent_intake_coverage_verified": False,
            "supplied_intake_coverage": intake_coverage,
        },

        "evaluation_summary": {
            "occurrence_count": evaluation_count,
            "state_counts": payload_distribution(
                "EVALUATION", "evaluation_state"
            ),
            "status_counts": payload_distribution(
                "EVALUATION", "evaluation_status"
            ),
            "applicability_counts": payload_distribution(
                "EVALUATION", "applicability_state"
            ),
        },

        "decision_summary": {
            "decision_counts": payload_distribution(
                "DECISION_STATE", "decision"
            ),
        },

        "execution_summary": {
            "occurrence_count": execution_count,
            "disposition_counts": payload_distribution(
                "EXECUTION", "execution_disposition"
            ),
            "status_counts": payload_distribution(
                "EXECUTION", "execution_status"
            ),
            "outcome_counts": payload_distribution(
                "OUTCOME", "outcome"
            ),
        },

        "aidoa_summary": {
            "scope": "SELECTED_TRANSACTION_SNAPSHOTS",
            "dictionary_and_mapping_versions": [
                {
                    "dictionary_id": version[0],
                    "dictionary_version": version[1],
                    "mapping_configuration_id": version[2],
                    "mapping_configuration_version": version[3],
                }
                for version in sorted(versions)
            ],
            "mapping_record_count": len(mapping_ids),
            "mapping_status_counts": distribution(mapping_states),
            "classified_transaction_count": len(mapped_transactions),
            "missing_mapping_transaction_ids":
                sorted(missing_mapping_ids),
            "classification_axes": axis_summary,
            "unique_vigilance_event_count": len(event_ids),
            "vigilance_event_ids": sorted(event_ids),
        },

        "expedited_reporting_summary":
            expedited_reporting_summary,
        
        "evidence_summary": {
            "completeness_counts": distribution(completeness),
            "open_gap_type_counts": distribution(gap_types),
            "source_transaction_ids": sorted(transaction_index),
            "source_record_ids": sorted(record_index),
            "period_record_ids": sorted(
                row["record_id"]
                for rows in period_records.values()
                for row in rows
            ),
            "mapping_references": mapping_references,
        },

        "exposure": {
            "status": "NOT_AVAILABLE",
            "denominator": None,
            "denominator_definition": None,
            "rates_calculated": False,
        },

        "findings": findings,

        "assurance_limitations": [
            "Counts are based on supplied transaction snapshots.",
            "Period record counts use current, non-superseded evidence.",
            "Opening and closure counts are estimates from snapshot timestamps.",
            "Historical transaction transitions are not reconstructed.",
            "AIDOA counts describe selected snapshots, not period event incidence.",
            "Mapping content and intake coverage are not independently authenticated.",
            "Risk classifications do not establish realized harm.",
            "Evaluation states do not establish evaluation correctness.",
            "Exposure-based rates are not calculated.",
            "Expedited reporting counts use supplied report history only.",
            "Event counts and report counts are distinct.",
            "Expedited report coverage and authenticity are not independently verified.",
        ],

        "review_status": "PENDING",
        "report_history_persisted": False,
        "reporting_obligation_assessed": False,
        "independent_validation_completed": False,
        "execution_authorized": False,
        "external_reporting_authorized": False,
        "operational_use_authorized": False,
        "implementation_environment": "REFERENCE_IMPLEMENTATION",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("transactions", type=Path)
    parser.add_argument("mapping_results", type=Path)
    parser.add_argument("--period-start", required=True)
    parser.add_argument("--period-end", required=True)

    args = parser.parse_args()

    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))

    result = build_periodic_report(
        load(args.transactions),
        load(args.mapping_results),
        args.period_start,
        args.period_end,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
