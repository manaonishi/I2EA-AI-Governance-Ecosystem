import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml


DEFAULT_CONFIG = (
    Path(__file__).resolve().parents[1]
    / "scenario"
    / "02-fact-acquisition-configuration.yaml"
)

MISSING = object()


def resolve(value, context, results):
    if not isinstance(value, str) or "." not in value:
        return value

    prefix, field = value.split(".", 1)

    if prefix == "context":
        return context.get(field, MISSING)

    if prefix in results:
        result = results[prefix]

        if result["acquisition_status"] not in {
            "RETRIEVED", "MULTIPLE_MATCHES"
        }:
            return MISSING

        rows = result["acquired_value"]

        return [
            row[field] for row in rows
            if field in row
        ]

    if prefix.startswith("ACQ-"):
        return MISSING

    return value


def matches(
    record,
    conditions,
    context,
    results,
    optional=False
):
    for field, reference in conditions.items():

        value = resolve(reference, context, results)

        if value is MISSING or value is None:
            if optional:
                continue

            raise ValueError(
                f"Unresolved selector: {reference}"
            )

        if isinstance(value, list):
            if record.get(field, MISSING) not in value:
                return False

        elif record.get(field, MISSING) != value:
            return False

    return True


def select_record(record, rule, context, results):

    if not matches(
        record,
        rule.get("match", {}),
        context,
        results
    ):
        return False

    if not matches(
        record,
        rule.get("optional_match", {}),
        context,
        results,
        optional=True
    ):
        return False

    if not matches(
        record,
        rule.get("join", {}),
        context,
        results
    ):
        return False

    options = rule.get("selection", {}).get("any_of")

    if options is not None:
        return any(
            matches(record, option, context, results)
            for option in options
        )

    return True


def acquire(config_path, context, selected):

    config = yaml.safe_load(
        config_path.read_text(encoding="utf-8")
    )

    required = config["transaction_context"]["required"]

    missing = [
        key for key in required
        if context.get(key) is None
    ]

    if missing:
        raise ValueError(
            f"Missing transaction context: {missing}"
        )

    repo = (
        config_path.parent
        / config["master_data"]["repository"]
    ).resolve()

    rules = {
        rule["acquisition_id"]: rule
        for rule in config["acquisition_rules"]
    }

    selected = set(selected)

    if not selected or selected - rules.keys():
        raise ValueError(
            "Select valid master-data acquisition IDs."
        )

    # Dependencies must be explicitly selected.

    results = {}

    for acquisition_id, rule in rules.items():

        if acquisition_id not in selected:
            continue

        path = (repo / rule["file"]).resolve()

        if not path.is_relative_to(repo):
            raise ValueError(
                "Master-data path outside repository."
            )

        values = []
        references = []
        source_hash = None
        reason = None

        omitted_optional_selectors = []

        for field, reference in rule.get(
            "optional_match", {}
        ).items():

            value = resolve(reference, context, results)

            if value is MISSING or value is None:

                omitted_optional_selectors.append({
                    "field": field,
                    "reference": reference,
                    "reason": "NOT_SPECIFIED",
                })
        
        try:
            raw = path.read_bytes()

            source_hash = hashlib.sha256(raw).hexdigest()

            records = json.loads(raw)[rule["collection"]]

            if not isinstance(records, list):
                raise ValueError(
                    "Source collection must be a list."
                )

            for index, record in enumerate(records):

                if not select_record(
                    record, rule, context, results
                ):
                    continue

                values.append({
                    field: record[field]
                    for field in rule["retrieve"]
                    if field in record
                })

                references.append({
                    "file": rule["file"],
                    "collection": rule["collection"],
                    "record_index": index,
                })

            if not values:
                status = "NOT_FOUND"

            elif len(values) > 1 and (
                rule["cardinality"] == "ONE"
                or rule["subject"] in {
                    "DOCUMENT",
                    "FOLDER",
                    "PROJECT_CONTACT"
                }
            ):
                status = "MULTIPLE_MATCHES"

            else:
                status = "RETRIEVED"

        except (
            OSError,
            ValueError,
            KeyError,
            TypeError
        ) as exc:

            status = "SOURCE_UNAVAILABLE"

            values = []
            references = []

            reason = str(exc)

        results[acquisition_id] = {

            "fact_id": (
                f'{context["transaction_id"]}'
                f'-{acquisition_id}'
            ),

            "transaction_id":
                context["transaction_id"],

            "parent_transaction_id":
                context["parent_transaction_id"],

            "acquisition_id":
                acquisition_id,

            "source_id":
                rule["source"],

            "source_record_reference":
                references,

            "source_sha256":
                source_hash,

            "acquired_at":
                datetime.now(timezone.utc).isoformat(),

            "acquired_value":
                values,

            "acquisition_status":
                status,

            "omitted_optional_selectors":
                omitted_optional_selectors,
            
            "reason":
                reason,
        }

    return {
        "configuration_id":
            config["configuration_id"],

        "configuration_version":
            config["version"],

        "transaction_id":
            context["transaction_id"],

        "facts":
            list(results.values()),
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "context",
        type=Path
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG
    )

    parser.add_argument(
        "--acquire",
        nargs="+",
        required=True
    )

    args = parser.parse_args()

    context = json.loads(
        args.context.read_text(encoding="utf-8")
    )

    output = acquire(
        args.config.resolve(),
        context,
        args.acquire
    )

    print(
        json.dumps(
            output,
            indent=2,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
