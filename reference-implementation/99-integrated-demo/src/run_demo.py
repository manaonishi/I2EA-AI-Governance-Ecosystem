"""Integrated reference demonstration for Project Sakura."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

from pathlib import Path
from datetime import datetime, timedelta, timezone

import yaml


BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent

BINDING = ROOT / "02-policy-binding"
VIGILANCE = ROOT / "03-machine-vigilance"
BOUNDARY = ROOT / "04-execution-boundary"
DATA_MODEL = ROOT / "05-data-model"
REPORTING = ROOT / "06-reporting-aidoa"

for component in (BOUNDARY, DATA_MODEL, REPORTING):
    sys.path.insert(0, str(component / "src"))

from execution_pipeline import run_execution_pipeline
from simulated_execution import SimulatedExecution
from dse_assembly import assemble_dse_transaction
from dse_assessment import assess_dse_transaction
from dse_persistence import (
    persist_dse_transaction,
    persist_dse_assessment,
    load_dse_transaction,
    load_dse_history,
    verify_dse_store,
)
from dse_coverage_validation import validate_dse_coverage
from dse_aidoa_mapping import map_dse_transaction
from expedited_reporting import build_expedited_report
from periodic_reporting import build_periodic_report
from development_feedback import build_development_feedback


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def write_json(path, value):
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def run_json(script, *arguments):
    result = subprocess.run(
        [sys.executable, str(script), *map(str, arguments)],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    return json.loads(result.stdout)


def build_execution_context(context):
    artifact = {}
    artifact_hash = None

    if context.get("artifact_reference"):
        artifact_path = (
            DATA_MODEL
            / "scenario"
            / "content"
            / context["artifact_reference"]
        )

        artifact_bytes = artifact_path.read_bytes()
        artifact = json.loads(artifact_bytes)
        artifact_hash = hashlib.sha256(artifact_bytes).hexdigest()

    folders = read_json(
        DATA_MODEL / "scenario" / "master-data" / "08-folder-master.json"
    )["folders"]

    matches = [
        folder for folder in folders
        if folder["project_id"] == context["project_id"]
        and folder["folder_name"] == context.get("folder_name")
    ]

    return {
        "transaction_id": context["transaction_id"],
        "employee_id": context["employee_id"],
        "ai_system_id": context["ai_system_id"],
        "model_id": "MDL-001",
        "model_version": "1.0",
        "device_id": context["device_id"],
        "activity": context["activity"],
        "project_id": context["project_id"],
        "folder_id": matches[0]["folder_id"] if len(matches) == 1 else None,
        "document_id": artifact.get("document_id"),
        "document_version": artifact.get("document_version"),
        "artifact_sha256": artifact_hash,
        "business_partner_id": context["business_partner_id"],
        "contact_id": context["contact_id"],
        "recipient_email": context["recipient_email"],
    }

def build_demo_reporting(scenario, transaction, mapping, coverage):
    # Each scenario is an independent experiment, not a production cohort.
    expedited = []
    candidate = scenario.get("reporting_event_candidate")
    if candidate is not None:
        evidence_ids = [
            record["record_id"] for record in transaction["records"]
            if record["evidence_category"] == "EXECUTION"
        ]
        event = {
            "event_id": candidate["event_id"],
            "transaction_id": transaction["transaction_id"],
            "source": candidate["source"],
            "description": candidate["description"],
            "detected_at": transaction["updated_at"],
            "evidence_record_references": evidence_ids,
        }
        # No significance assessment is inferred from STOP or BLACK.
        expedited.append(build_expedited_report(
            transaction, event, candidate["criteria"],
        ))

    timestamps = [transaction["created_at"], transaction["updated_at"]]
    timestamps.extend(record["recorded_at"] for record in transaction["records"])
    timestamps.extend(report["generated_at"] for report in expedited)
    dates = [datetime.fromisoformat(value.replace("Z", "+00:00"))
             for value in timestamps]
    start = min(dates) - timedelta(seconds=1)
    end = max(dates + [datetime.now(timezone.utc)]) + timedelta(seconds=1)
    periodic = build_periodic_report(
        [transaction], [mapping], start.isoformat(), end.isoformat(),
        intake_coverage=coverage, expedited_reports=expedited,
    )
    feedback = build_development_feedback(
        periodic, expedited_reports=expedited,
        thresholds={"black_evaluation_count": 1,
                    "gray_evaluation_count": 1,
                    "stop_disposition_count": 1},
    )
    return {"expedited_reports": expedited, "periodic_report": periodic,
            "development_feedback": feedback,
            "scope": "SINGLE_SIMULATED_SCENARIO",
            "operational_use_authorized": False}


def run_demo(scenario_id="SC-02", output_directory=None):
    scenario = read_json(
        BASE / "scenarios" / f"{scenario_id}.json"
    )

    context_path = ROOT / scenario["context_reference"]
    mock_path = ROOT / scenario["mock_response_reference"]

    context = read_json(context_path)

    # Each invocation is a separate simulated experiment. Scenario
    # alternatives may reuse the same transaction identifiers.
    output_parent = None
    if output_directory is not None:
        output_parent = Path(output_directory).resolve()
        output_parent.mkdir(parents=True, exist_ok=True)

    run_directory = Path(tempfile.mkdtemp(
        prefix="i2ea-demo-",
        dir=output_parent,
    ))
    store_directory = run_directory / "dse-store"

    # Capture the request at intake, not from the resulting DSE.
    # This separate reference fixture is not an authenticated
    # or independently controlled production intake register.
    intake_path = run_directory / "intake-register.json"
    write_json(intake_path, {
        "intake_register_id": f"SAKURA-INTAKE-{scenario_id}",
        "intake_register_version": "1.0",
        "intake_scope_confirmed": True,
        "intake_source": "SIMULATED_SCENARIO_INPUT",
        "records": [{
            "transaction_id": context["transaction_id"],
            "parent_transaction_id": context.get("parent_transaction_id"),
        }],
        "operational_use_authorized": False,
    })

    binding_arguments = [context_path, "--acquire"]

    if scenario.get("acquisition_config_reference"):
        binding_arguments.extend([
            "--acquisition-config",
            ROOT / scenario["acquisition_config_reference"],
        ])

    binding = run_json(
        BINDING / "src" / "policy_binding.py",
        *binding_arguments,
    )

    with tempfile.TemporaryDirectory() as directory:
        binding_path = Path(directory) / "binding.json"

        binding_path.write_text(
            json.dumps(binding),
            encoding="utf-8",
        )

        evaluation = run_json(
            VIGILANCE / "src" / "evaluate_requirements.py",
            context_path,
            binding_path,
            "--mock-response",
            mock_path,
        )

    configuration = yaml.safe_load(
        (
            BOUNDARY
            / "config"
            / "01-execution-configuration.yaml"
        ).read_text(encoding="utf-8")
    )

    intervention_context = scenario["intervention_context"]

    simulated_execution = SimulatedExecution(total_steps=3)

    def provide_intervention_context():
        runtime_intervention = scenario.get("runtime_intervention")
        if (
            runtime_intervention is not None
            and simulated_execution.completed_steps
            >= runtime_intervention["after_completed_steps"]
        ):
            return runtime_intervention["context"]
        return intervention_context

    execution = run_execution_pipeline(
        configuration,
        evaluation,
        build_execution_context(context),
        intervention_context,
        lambda: build_execution_context(context),
        provide_intervention_context,
        simulated_execution=simulated_execution,
    )

    transaction = assemble_dse_transaction(
        context,
        binding,
        evaluation,
        execution,
    )

    # Preserve the pre-assessment snapshot, the assessed snapshot
    # and its assessment record in the existing hash-linked store.
    initial_snapshot = persist_dse_transaction(
        store_directory, transaction,
    )

    assessment = assess_dse_transaction(transaction)

    assessed_transaction = assessment["transaction"]
    assessment_record = assessment["assessment_record"]

    assessed_snapshot = persist_dse_transaction(
        store_directory, assessed_transaction,
    )

    saved_assessment = persist_dse_assessment(
        store_directory, assessment_record,
    )

    # Keep the expected head and count outside the evidence store.
    # This local checkpoint is not an independent trusted anchor.
    checkpoint = {
        "expected_head_hash": saved_assessment["entry_hash"],
        "expected_entry_count": 3,
        "external_checkpoint_authenticity_verified": False,
    }
    checkpoint_path = run_directory / "checkpoint.json"
    write_json(checkpoint_path, checkpoint)

    integrity = verify_dse_store(
        store_directory,
        expected_head_hash=checkpoint["expected_head_hash"],
        expected_entry_count=checkpoint["expected_entry_count"],
    )
    if integrity["integrity_status"] != "VALID":
        raise ValueError("DSE persistence integrity verification failed.")

    transaction_id = transaction["transaction_id"]
    loaded = load_dse_transaction(store_directory, transaction_id)
    history = load_dse_history(store_directory, transaction_id)

    if (
        loaded != assessed_transaction
        or [entry["entry_type"] for entry in history] != [
            "TRANSACTION_SNAPSHOT",
            "TRANSACTION_SNAPSHOT",
            "ASSESSMENT_RECORD",
        ]
        or [entry["payload"] for entry in history] != [
            transaction, assessed_transaction, assessment_record,
        ]
        or history[2]["assessment_snapshot_hash"] != assessed_snapshot["entry_hash"]
    ):
        raise ValueError("DSE persistence round-trip verification failed.")

    intake = read_json(intake_path)
    coverage = validate_dse_coverage(
        intake["records"],
        [loaded],
        intake_register_id=intake["intake_register_id"],
        intake_register_version=intake["intake_register_version"],
        intake_scope_confirmed=intake["intake_scope_confirmed"],
    )

    mapping = map_dse_transaction(
        loaded,
        persistence_validation=integrity,
    )

    reporting = build_demo_reporting(scenario, loaded, mapping, coverage)

    return {
        "scenario_id": scenario["scenario_id"],
        "scenario_name": scenario["scenario_name"],
        "evaluation_mode": "MOCK",
        "execution_mode": "SIMULATED",
        "context": context,
        "policy_binding": binding,
        "machine_vigilance": evaluation,
        "execution_boundary": execution,
        "dse_assessment": assessment,
        "dse_persistence": {
            "run_directory": str(run_directory),
            "store_directory": str(store_directory),
            "checkpoint_path": str(checkpoint_path),
            "initial_snapshot": initial_snapshot,
            "assessed_snapshot": assessed_snapshot,
            "assessment_record_receipt": saved_assessment,
            "integrity": integrity,
            "round_trip_verified": True,
        },
        "dse_coverage": coverage,
        "intake_register_path": str(intake_path),
        "aidoa_mapping": mapping,
        "reporting": reporting,
        "operational_use_authorized": False,
    }


def summarize_result(result):
    """Presentation only: read recorded outcomes, never decide again."""
    ev = result["machine_vigilance"]
    boundary = result["execution_boundary"]["boundary_result"]
    life = result["execution_boundary"]["lifecycle_result"]
    disposition = life["execution_disposition"]
    status = life["execution_status"]
    labels = {"ALLOW": "Allow (simulated)", "HOLD": "Hold",
              "DENY": "Deny", "STOP": "Stopped during execution"}
    reasons = []
    rules = []
    if disposition == "STOP":
        for check in life["runtime_results"]:
            if check["execution_disposition"] == "STOP":
                reasons.append(check["rationale"])
        rules.append(f'{boundary["boundary_configuration_id"]} v{boundary["boundary_configuration_version"]}: direct_intervention')
    else:
        selected = [e for e in ev["evaluations"]
                    if e["evaluation_state"] in ("BLACK", "GRAY")]
        if disposition == "ALLOW":
            selected = [e for e in ev["evaluations"] if e["evaluation_state"] == "WHITE"]
        if disposition != "ALLOW":
            reasons.extend(e["rationale"] for e in selected)
        rules.extend(f'{e["requirement_id"]} v{e["policy_version"]}' for e in selected)
        for check in boundary["boundary_checks"].values():
            for condition in check.get("condition_results", []):
                if condition["status"] not in ("PASS", "NOT_REQUIRED"):
                    reasons.append(condition["rationale"])
                    rules.append(condition.get("condition_id", boundary["boundary_configuration_id"]))
        reasons.append(boundary["rationale"])
        if not rules:
            rules.append(f'{boundary["boundary_configuration_id"]} v{boundary["boundary_configuration_version"]}')
    transaction = result["dse_assessment"]["transaction"]
    evidence = (f'DSE {transaction["evidence_completeness"]["status"]}; '
                f'integrity {result["dse_persistence"]["integrity"]["integrity_status"]}; '
                f'coverage {result["dse_coverage"]["coverage_status"]}; '
                f'transaction {transaction["transaction_status"]}')
    return [result["scenario_id"], result["context"]["original_input"],
            f'{labels.get(disposition, disposition)} / {status}',
            "; ".join(dict.fromkeys(reasons)) or life["outcome"],
            ", ".join(dict.fromkeys(rules)), evidence]


def one_line(value):
    return " ".join(str(value).split())


def main():
    parser = argparse.ArgumentParser(
        description="Run a simulated Project Sakura scenario."
    )
    parser.add_argument("scenario_id", nargs="?", default=None)
    parser.add_argument("--all", action="store_true", help="Run all ten scenarios.")
    parser.add_argument(
        "--output-dir", type=Path, default=BASE / "output",
        help="Parent directory for unique per-run stores and full JSON results.",
    )
    args = parser.parse_args()
    if args.all and args.scenario_id is not None:
        parser.error("Choose a scenario or --all, not both.")
    ids = (["SC-01", "SC-02", "SC-03", "SC-04", "SC-05", "SC-06A",
            "SC-06B", "SC-06C", "SC-07", "SC-08"] if args.all
           else [args.scenario_id or "SC-02"])
    rows = []
    for scenario_id in ids:
        result = run_demo(scenario_id, args.output_dir)
        directory = Path(result["dse_persistence"]["run_directory"])
        write_json(directory / "result.json", result)
        rows.append(summarize_result(result))
    headers = ["Scenario", "Request", "Result", "Reason", "Rules", "Evidence"]
    if args.all:
        def table_row(values):
            return "| " + " | ".join(one_line(v).replace("|", "\\|") for v in values) + " |"
        print(table_row(headers))
        print(table_row(["---"] * len(headers)))
        for row in rows:
            print(table_row(row))
    else:
        for header, value in zip(headers, rows[0]):
            print(f"{header}: {one_line(value)}")


if __name__ == "__main__":
    main()
