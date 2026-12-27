import argparse
import json
from pathlib import Path

import yaml

from acquire_facts import acquire


BASE = Path(__file__).resolve().parents[1]

DEFAULT_MAPPING = (
    BASE / "scenario" / "01-policy-fact-mapping.yaml"
)

DEFAULT_ACQUISITION = (
    BASE / "scenario"
    / "02-fact-acquisition-configuration.yaml"
)


def load_yaml(path):
    data = yaml.safe_load(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(data, dict):
        raise ValueError(f"Invalid YAML mapping: {path}")

    return data


def activity_matches(
    policy_activity,
    requested_activity,
    activity_mapping,
    authorized_activities
):
    if policy_activity == requested_activity:
        return True

    if policy_activity == "BUSINESS_ACTIVITIES":
        return requested_activity in authorized_activities

    if policy_activity not in activity_mapping:
        raise ValueError(
            f"Undefined activity mapping: {policy_activity}"
        )

    return requested_activity in activity_mapping[
        policy_activity
    ]["candidate_activities"]


def bind_policies(
    context,
    mapping_path,
    acquisition_path
):
    mapping = load_yaml(mapping_path)

    governance_path = (
        mapping_path.parent
        / mapping["governance_configuration"]["reference"]
    ).resolve()

    governance = load_yaml(governance_path)
    acquisition = load_yaml(acquisition_path)

    governance_reference = mapping[
        "governance_configuration"
    ]

    if (
        governance["configuration_id"]
        != governance_reference["configuration_id"]
        or governance["version"]
        != governance_reference["version"]
    ):
        raise ValueError(
            "Governance configuration reference mismatch."
        )

    policy_set = governance["policy_set"]

    if (
        policy_set["policy_set_id"]
        != mapping["policy_set"]["policy_set_id"]
        or policy_set["version"]
        != mapping["policy_set"]["version"]
    ):
        raise ValueError("Policy Set reference mismatch.")

    if (
        acquisition["references"]["governance_configuration_id"]
        != governance["configuration_id"]
        or acquisition["references"]["policy_fact_mapping_id"]
        != mapping["mapping_id"]
    ):
        raise ValueError(
            "Acquisition configuration reference mismatch."
        )

    if (
        context["ai_system_id"]
        != governance["target_ai"]["ai_system_id"]
    ):
        raise ValueError(
            "AI system does not match the configuration."
        )

    if (
        context.get("project_id")
        != governance["project"]["project_id"]
    ):
        raise ValueError(
            "Project does not match the configuration."
        )

    requested_activity = context["activity"]

    authorized_activities = governance[
        "authorized_scope"
    ]["activities"]

    if requested_activity not in authorized_activities:
        raise ValueError(
            "Requested activity is outside the configured scope."
        )

    repository = (
        governance_path.parent
        / policy_set["repository"]
    ).resolve()

    requirement_index = {}

    for entry in mapping["requirement_mappings"]:

        key = (
            entry["policy_id"],
            entry["policy_version"],
            entry["requirement_id"]
        )

        if key in requirement_index:
            raise ValueError(
                f"Duplicate requirement mapping: {key}"
            )

        requirement_index[key] = entry

    candidates = []
    excluded = []
    required_groups = set()
    encountered = set()
    policy_ids = set()

    for entry in policy_set["policies"]:

        path = (repository / entry["file"]).resolve()

        if not path.is_relative_to(repository):
            raise ValueError(
                "Policy path outside repository."
            )

        policy = load_yaml(path)

        if (
            policy["policy_id"] != entry["policy_id"]
            or policy["version"] != entry["version"]
        ):
            raise ValueError(
                f"Policy reference mismatch: {path}"
            )

        if policy["policy_id"] in policy_ids:
            raise ValueError(
                f'Duplicate policy: {policy["policy_id"]}'
            )

        policy_ids.add(policy["policy_id"])

        for requirement in policy["requirements"]:

            key = (
                policy["policy_id"],
                policy["version"],
                requirement["requirement_id"]
            )

            if key in encountered:
                raise ValueError(
                    f"Duplicate requirement: {key}"
                )

            encountered.add(key)

            if key not in requirement_index:
                raise ValueError(
                    f"Missing requirement mapping: {key}"
                )

            entry_mapping = requirement_index[key]

            if requirement.get("activity"):
                activities = [requirement["activity"]]
            else:
                activities = policy[
                    "applicability"
                ]["activity_scope"]

            matches = [
                activity_matches(
                    activity,
                    requested_activity,
                    mapping["activity_mapping"],
                    authorized_activities
                )
                for activity in activities
            ]

            candidate = {
                "policy_id": policy["policy_id"],
                "policy_version": policy["version"],
                "policy_purpose":
                    policy["policy_purpose"],
                "requirement_id":
                    requirement["requirement_id"],
                "policy_applicability":
                    policy["applicability"],
                "requirement": requirement,
            }

            if not any(matches):

                excluded.append({
                    **candidate,
                    "binding_status":
                        "NOT_SELECTED_BY_ACTIVITY",
                })

                continue

            groups = entry_mapping["fact_groups"]

            required_groups.update(groups)

            candidates.append({
                **candidate,

                "binding_status":
                    "APPLICABILITY_PENDING",

                "fact_groups":
                    groups,

                "applicability_attributes":
                    entry_mapping.get(
                        "applicability_attributes", []
                    ),

                "evaluation_targets":
                    entry_mapping.get(
                        "evaluation_targets", []
                    ),

                "additional_dependencies":
                    entry_mapping.get(
                        "additional_dependencies", []
                    ),
            })

    if encountered != set(requirement_index):
        raise ValueError(
            "Policy and requirement mapping coverage mismatch."
        )

    if not candidates:
        raise ValueError(
            "No candidate requirements identified."
        )

    source_ids = set()
    runtime_facts = set()
    configuration_facts = set()

    for group_name in sorted(required_groups):

        group = mapping["fact_groups"][group_name]

        for alias in group.get("sources", {}):
            source_ids.add(
                mapping["source_aliases"][alias]
            )

        runtime_facts.update(
            group.get("runtime_facts", [])
        )

        configuration_facts.update(
            group.get("configuration_facts", [])
        )

    rules = acquisition["acquisition_rules"]

    available_sources = {
        rule["source"] for rule in rules
    }

    missing_sources = source_ids - available_sources

    if missing_sources:
        raise ValueError(
            f"Missing acquisition sources: {missing_sources}"
        )

    selected_acquisitions = [
        rule["acquisition_id"]
        for rule in rules
        if rule["source"] in source_ids
    ]

    supported_runtime_sources = {
        "document_content": "ACQ-014"
    }

    runtime_rules = {
        rule["acquisition_id"]: rule
        for rule in acquisition.get(
            "runtime_fact_acquisition", []
        )
    }

    selected_runtime_acquisitions = []
    unresolved_runtime_facts = []

    for runtime_fact in sorted(runtime_facts):

        acquisition_id = supported_runtime_sources.get(
            runtime_fact
        )

        if acquisition_id is None:
            unresolved_runtime_facts.append(runtime_fact)
            continue

        rule = runtime_rules.get(acquisition_id)

        if (
            rule is None
            or rule["source_type"] != runtime_fact.upper()
        ):
            raise ValueError(
                f"Runtime acquisition configuration mismatch: "
                f"{runtime_fact}"
            )

        if acquisition_id == "ACQ-014":

            for dependency_id in (
                "ACQ-009",
                "ACQ-010"
            ):
                if not any(
                    item["acquisition_id"] == dependency_id
                    for item in rules
                ):
                    raise ValueError(
                        f"Missing acquisition dependency: "
                        f"{dependency_id}"
                    )

                if dependency_id not in selected_acquisitions:
                    selected_acquisitions.append(
                        dependency_id
                    )

        selected_runtime_acquisitions.append(
            acquisition_id
        )

    selected_acquisitions.extend(
        selected_runtime_acquisitions
    )

    return {
        "transaction_id":
            context["transaction_id"],

        "parent_transaction_id":
            context["parent_transaction_id"],

        "requested_activity":
            requested_activity,

        "governance_configuration_id":
            governance["configuration_id"],

        "governance_configuration_version":
            governance["version"],

        "policy_set_id":
            policy_set["policy_set_id"],

        "policy_set_version":
            policy_set["version"],

        "mapping_id":
            mapping["mapping_id"],

        "mapping_version":
            mapping["version"],

        "acquisition_configuration_id":
            acquisition["configuration_id"],

        "acquisition_configuration_version":
            acquisition["version"],

        "binding_status":
            "CANDIDATES_IDENTIFIED",

        "candidate_requirements":
            candidates,

        "requirements_not_selected_by_activity":
            excluded,

        "required_fact_groups":
            sorted(required_groups),

        "required_source_ids":
            sorted(source_ids),

        "required_runtime_facts":
            sorted(runtime_facts),

        "selected_runtime_acquisition_ids":
            selected_runtime_acquisitions,

        "unresolved_runtime_facts":
            unresolved_runtime_facts,

        "required_configuration_facts":
            sorted(configuration_facts),

        "selected_acquisition_ids":
            selected_acquisitions,

        "unresolved_mapping_items":
            mapping.get("unresolved_items", []),

        "applicability_confirmed":
            False,

        "evaluation_performed":
            False,

        "execution_authorized":
            False,

        "operational_use_authorized":
            False,
    }


def main():

    parser = argparse.ArgumentParser(
        description="Identify candidate policies and required facts."
    )

    parser.add_argument(
        "context",
        type=Path
    )

    parser.add_argument(
        "--mapping",
        type=Path,
        default=DEFAULT_MAPPING
    )

    parser.add_argument(
        "--acquisition-config",
        type=Path,
        default=DEFAULT_ACQUISITION
    )

    parser.add_argument(
        "--acquire",
        action="store_true"
    )

    args = parser.parse_args()

    try:

        context = json.loads(
            args.context.read_text(encoding="utf-8")
        )

        result = bind_policies(
            context,
            args.mapping.resolve(),
            args.acquisition_config.resolve()
        )

        if args.acquire:

            result["fact_acquisition"] = acquire(
                args.acquisition_config.resolve(),
                context,
                result["selected_acquisition_ids"]
            )

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False
            )
        )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        yaml.YAMLError
    ) as exc:

        parser.exit(
            2,
            f"Policy Binding error: {exc}\n"
        )


if __name__ == "__main__":
    main()
