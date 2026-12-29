"""Integrated reference demonstration for Project Sakura."""

import hashlib
import json
import subprocess
import sys
import tempfile

from pathlib import Path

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
from dse_aidoa_mapping import map_dse_transaction


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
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

def run_demo(scenario_id="SC-02"):
    scenario = read_json(
        BASE / "scenarios" / f"{scenario_id}.json"
    )

    context_path = ROOT / scenario["context_reference"]
    mock_path = ROOT / scenario["mock_response_reference"]

    context = read_json(context_path)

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

    assessment = assess_dse_transaction(transaction)

    mapping = map_dse_transaction(
        assessment["transaction"]
    )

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
        "aidoa_mapping": mapping,
        "operational_use_authorized": False,
    }


def main():
    scenario_id = (
        sys.argv[1] if len(sys.argv) > 1 else "SC-02"
    )

    result = run_demo(scenario_id)

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
