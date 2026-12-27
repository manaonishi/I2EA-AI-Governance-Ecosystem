
"""I2EA Translation Hub: Structural Policy Change Detection.

Compare two versions of a machine-readable policy using stable
Policy IDs and Requirement IDs.

This module supports change management. It does not determine
semantic equivalence, approve policy changes, or authorize execution.
"""

import argparse
import json
from pathlib import Path

import yaml


def load_policy(path):
    """Load a machine-readable policy from a YAML file."""

    with Path(path).open(encoding="utf-8") as f:
        policy = yaml.safe_load(f)

    if (
        not isinstance(policy, dict)
        or not policy.get("policy_id")
        or not policy.get("version")
    ):
        raise ValueError(f"Invalid policy: {path}")

    return policy


def index_records(records, keys):
    """Index records using stable identifiers."""

    if not isinstance(records, list):
        raise ValueError("Expected a list of records")

    indexed = {}

    for record in records:
        key = tuple(record[k] for k in keys)

        if key in indexed:
            raise ValueError(f"Duplicate record: {key}")

        indexed[key] = record

    return indexed


def compare_mapping(old, new):
    """Detect added, removed, and modified entries."""

    changes = []

    for key in sorted(old.keys() | new.keys()):

        if key not in old:
            changes.append({
                "key": key,
                "change": "ADDED",
                "new": new[key],
            })

        elif key not in new:
            changes.append({
                "key": key,
                "change": "REMOVED",
                "old": old[key],
            })

        elif old[key] != new[key]:
            changes.append({
                "key": key,
                "change": "MODIFIED",
                "old": old[key],
                "new": new[key],
            })

    return changes


def compare_policies(old, new):
    """Compare two versions of the same policy."""

    if old["policy_id"] != new["policy_id"]:
        raise ValueError("Policy IDs must match")

    sections = {}

    # Compare requirements and explicit policy relationships.
    record_sections = [
        ("requirements", ("requirement_id",)),
        ("related_policies", ("policy_id", "relationship")),
    ]

    for section, keys in record_sections:

        old_records = index_records(
            old.get(section, []), keys
        )

        new_records = index_records(
            new.get(section, []), keys
        )

        sections[section] = compare_mapping(
            old_records, new_records
        )

        for change in sections[section]:
            change["key"] = list(change["key"])

    # Compare all remaining policy attributes.
    excluded = {"requirements", "related_policies"}

    sections["policy_attributes"] = compare_mapping(
        {
            k: v for k, v in old.items()
            if k not in excluded
        },
        {
            k: v for k, v in new.items()
            if k not in excluded
        },
    )

    return {
        "policy_id": old["policy_id"],
        "old_version": old["version"],
        "new_version": new["version"],
        "changes": sections,
        "human_review_required": any(sections.values()),
    }


def main():
    """Command-line interface."""

    parser = argparse.ArgumentParser(
        description=(
            "Compare two versions of a "
            "machine-readable policy."
        )
    )

    parser.add_argument("old_policy")
    parser.add_argument("new_policy")

    args = parser.parse_args()

    try:
        old = load_policy(args.old_policy)
        new = load_policy(args.new_policy)

        result = compare_policies(old, new)

        print(json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
            default=str,
        ))

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        yaml.YAMLError,
    ) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
