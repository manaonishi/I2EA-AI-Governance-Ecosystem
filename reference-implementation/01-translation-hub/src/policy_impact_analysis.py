
"""I2EA Translation Hub: Policy Change Impact Analysis.

Identify potentially affected policies through explicit policy
relationships and reverse dependency traversal.

This module identifies review candidates. It does not establish
actual semantic impact, approve changes, or authorize execution.
"""

import argparse
import json
from collections import defaultdict, deque
from pathlib import Path

import yaml

from policy_diff import load_policy, compare_policies


def load_policy_set(directory):
    """Load a policy set from YAML files."""

    directory = Path(directory)

    if not directory.is_dir():
        raise ValueError(
            f"Policy directory not found: {directory}"
        )

    policies = {}

    paths = sorted(
        list(directory.rglob("*.yaml"))
        + list(directory.rglob("*.yml"))
    )

    for path in paths:

        policy = load_policy(path)
        policy_id = policy["policy_id"]

        if policy_id in policies:
            raise ValueError(
                f"Duplicate Policy ID: {policy_id}"
            )

        policies[policy_id] = policy

    if not policies:
        raise ValueError("No policy files found")

    return policies


def build_reverse_dependencies(policies):
    """Index policies by the policies they reference."""

    dependencies = defaultdict(list)
    unresolved_references = []

    for policy_id, policy in sorted(policies.items()):

        for relation in policy.get("related_policies", []):

            target_id = relation["policy_id"]
            relationship = relation["relationship"]

            dependencies[target_id].append({
                "referencing_policy_id": policy_id,
                "relationship": relationship,
            })

            if target_id not in policies:
                unresolved_references.append({
                    "referencing_policy_id": policy_id,
                    "referenced_policy_id": target_id,
                    "relationship": relationship,
                })

    return dependencies, unresolved_references


def trace_impact(changed_policy_id, dependencies):
    """Trace direct and indirect reverse dependencies.

    Previously visited policies are not traversed again,
    preventing infinite loops in circular relationships.
    """

    visited = {changed_policy_id}

    queue = deque([
        (changed_policy_id, 0, [changed_policy_id])
    ])

    candidates = []

    while queue:

        current_id, depth, path = queue.popleft()

        for relation in dependencies.get(current_id, []):

            affected_id = relation["referencing_policy_id"]

            if affected_id in visited:
                continue

            visited.add(affected_id)

            next_depth = depth + 1
            next_path = path + [affected_id]

            candidates.append({
                "policy_id": affected_id,
                "impact_type": (
                    "DIRECT"
                    if next_depth == 1
                    else "INDIRECT"
                ),
                "dependency_depth": next_depth,
                "dependency_path": next_path,
                "relationship": relation["relationship"],
                "review_status": "PENDING_HUMAN_REVIEW",
            })

            queue.append((
                affected_id,
                next_depth,
                next_path,
            ))

    return candidates


def analyze_impact(old_policy, new_policy, policies):
    """Identify review candidates following a policy change."""

    difference = compare_policies(
        old_policy,
        new_policy,
    )

    changed_id = difference["policy_id"]

    if changed_id not in policies:
        raise ValueError(
            f"Changed policy not found in policy set: "
            f"{changed_id}"
        )

    if policies[changed_id] not in (old_policy, new_policy):
        raise ValueError(
            "Policy set contains an unexpected version "
            "of the changed policy"
        )

    # Construct both pre-change and post-change policy sets.
    old_set = dict(policies)
    new_set = dict(policies)

    old_set[changed_id] = old_policy
    new_set[changed_id] = new_policy

    old_dependencies, old_unresolved = (
        build_reverse_dependencies(old_set)
    )

    new_dependencies, new_unresolved = (
        build_reverse_dependencies(new_set)
    )

    # Preserve relationships present before or after the change.
    combined_dependencies = defaultdict(list)

    for dependency_set in (
        old_dependencies,
        new_dependencies,
    ):

        for policy_id, relations in dependency_set.items():

            for relation in relations:

                if relation not in combined_dependencies[policy_id]:
                    combined_dependencies[policy_id].append(
                        relation
                    )

    change_detected = difference["human_review_required"]

    candidates = []

    if change_detected:

        candidates = trace_impact(
            changed_id,
            combined_dependencies,
        )

        for candidate in candidates:

            policy = new_set[candidate["policy_id"]]

            candidate["policy_name"] = policy.get(
                "policy_name"
            )

            candidate["policy_version"] = policy["version"]

    direct_count = sum(
        candidate["impact_type"] == "DIRECT"
        for candidate in candidates
    )

    indirect_count = sum(
        candidate["impact_type"] == "INDIRECT"
        for candidate in candidates
    )

    return {
        "changed_policy_id": changed_id,
        "old_version": old_policy["version"],
        "new_version": new_policy["version"],
        "change_detected": change_detected,
        "policy_diff": difference,
        "analysis_method": (
            "DETERMINISTIC_REVERSE_DEPENDENCY_ANALYSIS"
        ),
        "summary": {
            "policies_in_scope": len(policies),
            "direct_review_candidates": direct_count,
            "indirect_review_candidates": indirect_count,
            "total_review_candidates": len(candidates),
        },
        "review_candidates": candidates,
        "unresolved_references": {
            "before_change": old_unresolved,
            "after_change": new_unresolved,
        },
        "reference_coverage_complete": not (
            old_unresolved or new_unresolved
        ),
        "human_review_required": change_detected,
        "semantic_impact_assessed": False,
        "downstream_configuration_impact_assessed": False,
        "approval_status": "NOT_ASSESSED",
    }


def main():
    """Command-line interface."""

    parser = argparse.ArgumentParser(
        description=(
            "Identify potentially affected policies "
            "following a policy change."
        )
    )

    parser.add_argument("old_policy")
    parser.add_argument("new_policy")
    parser.add_argument("policy_directory")

    args = parser.parse_args()

    try:

        old_policy = load_policy(args.old_policy)
        new_policy = load_policy(args.new_policy)

        policies = load_policy_set(
            args.policy_directory
        )

        result = analyze_impact(
            old_policy,
            new_policy,
            policies,
        )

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
