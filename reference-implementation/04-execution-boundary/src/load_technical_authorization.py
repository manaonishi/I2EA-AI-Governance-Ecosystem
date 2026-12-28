"""Load technical authorization from shared governance sources."""

import json
from pathlib import Path

import yaml


BASE = Path(__file__).resolve().parents[2]

GOVERNANCE_PATH = (
    BASE
    / "00-governance-configuration"
    / "scenario"
    / "01-governance-configuration.yaml"
)

MASTER_DATA = (
    BASE
    / "05-data-model"
    / "scenario"
    / "master-data"
)


def load_technical_authorization():

    governance = yaml.safe_load(
        GOVERNANCE_PATH.read_text(encoding="utf-8")
    )

    devices = json.loads(
        (MASTER_DATA / "11-device-master.json").read_text(
            encoding="utf-8"
        )
    )["devices"]

    ai_systems = json.loads(
        (MASTER_DATA / "10-ai-system-master.json").read_text(
            encoding="utf-8"
        )
    )["ai_systems"]

    target_ai = governance["target_ai"]

    environment = governance[
        "authorized_scope"
    ]["operating_environment"]

    authorized_device_ids = [
        device["device_id"]
        for device in devices
        if (
            device["management_status"] == "MANAGED"
            and device["authorization_status"] == "AUTHORIZED"
            and device["device_status"] == "ACTIVE"
        )
    ]

    authorized_ai_models = [
        {
            "ai_system_id": system["ai_system_id"],
            "model_id": system["model_id"],
            "model_version": system["model_version"],
        }
        for system in ai_systems
        if (
            system["ai_system_id"]
            == target_ai["ai_system_id"]

            and system["system_version"]
            == target_ai["system_version"]

            and system["deployment_environment"]
            == environment

            and system["system_status"] == "ACTIVE"
        )
    ]

    return {
        "governance_configuration_id":
            governance["configuration_id"],

        "governance_configuration_version":
            governance["version"],

        "authorized_device_ids":
            authorized_device_ids,

        "authorized_ai_models":
            authorized_ai_models,

        "authorization_mode":
            "SIMULATED",

        "operational_use_authorized":
            False,
    }
