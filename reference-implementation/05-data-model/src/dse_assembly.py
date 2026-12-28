from dse_record import (
    build_dse_record,
    build_source_reference,
    build_record_reference,
    require_identifier,
)

from dse_transaction import (
    create_dse_transaction,
    append_dse_record,
    close_dse_transaction,
)


def assemble_dse_transaction(
    context,
    binding_result,
    evaluation_result,
    execution_result,
):
    transaction_id = require_identifier(
        context.get("transaction_id"),
        "transaction_id",
    )

    parent_transaction_id = context.get(
        "parent_transaction_id"
    )

    transaction = create_dse_transaction(
        transaction_id=transaction_id,
        parent_transaction_id=parent_transaction_id,
    )

    record_index = {}

    def verify_transaction(payload):
        if not isinstance(payload, dict):
            raise ValueError("Invalid module output.")

        if payload.get("transaction_id") != transaction_id:
            raise ValueError(
                "Module output transaction mismatch."
            )

        if "parent_transaction_id" in payload:
            if (
                payload["parent_transaction_id"]
                != parent_transaction_id
            ):
                raise ValueError(
                    "Module output parent transaction mismatch."
                )

        if payload.get("operational_use_authorized") is True:
            raise ValueError(
                "Operational authorization is not permitted."
            )

    def add_record(
        category,
        payload,
        source_identifier,
        source_type="MODULE_OUTPUT",
        references=None,
        native_key=None,
        source_version=None,
        source_hash=None,
    ):
        nonlocal transaction

        if native_key is not None:
            if native_key in record_index:
                raise ValueError(
                    f"Duplicate native evidence key: {native_key}"
                )

        record = build_dse_record(
            transaction_id=transaction_id,
            parent_transaction_id=parent_transaction_id,
            evidence_category=category,
            payload=payload,
            source_references=[
                build_source_reference(
                    source_type=source_type,
                    source_identifier=source_identifier,
                    source_version=source_version,
                    source_hash=source_hash,
                )
            ],
            record_references=references or [],
        )

        transaction = append_dse_record(
            transaction,
            record,
        )

        if native_key is not None:
            record_index[native_key] = record

        return record

    def reference(record, relationship):
        return build_record_reference(
            record,
            relationship,
        )

    def native_reference(
        category,
        identifier,
        relationship,
    ):
        key = (category, identifier)

        if key not in record_index:
            raise ValueError(
                f"Unresolved evidence reference: {key}"
            )

        return reference(
            record_index[key],
            relationship,
        )

    for output in (
        binding_result,
        evaluation_result,
        execution_result,
    ):
        verify_transaction(output)

    if execution_result.get("execution_mode") != "SIMULATED":
        raise ValueError(
            "Unsupported execution mode."
        )

    # 1. Original request and transaction context

    request_record = add_record(
        category="CONTENT",
        payload=context,
        source_identifier=transaction_id,
        source_type="USER_REQUEST",
    )

    # 2. Policy Binding and candidate requirements

    policy_record = add_record(
        category="POLICY",
        payload=binding_result,
        source_identifier="policy_binding",
        references=[
            reference(
                request_record,
                "APPLIES_TO",
            )
        ],
    )

    # 3. Acquired facts

    acquisition = binding_result["fact_acquisition"]

    verify_transaction(acquisition)

    facts = acquisition["facts"]

    fact_records = []

    for fact in facts:
        verify_transaction(fact)

        fact_id = require_identifier(
            fact.get("fact_id"),
            "fact_id",
        )

        fact_record = add_record(
            category="FACT",
            payload=fact,
            source_identifier=fact_id,
            source_version=acquisition[
                "configuration_version"
            ],
            references=[
                reference(
                    policy_record,
                    "RELATED_TO",
                )
            ],
            native_key=("FACT", fact_id),
        )

        fact_records.append(fact_record)

        # Preserve acquired document content separately
        # without removing it from the original Fact.

        if (
            fact.get("acquisition_id") == "ACQ-014"
            and fact.get("acquisition_status") == "RETRIEVED"
        ):
            add_record(
                category="CONTENT",
                payload={
                    "fact_id": fact_id,
                    "acquired_value": fact["acquired_value"],
                    "source_record_reference": fact.get(
                        "source_record_reference"
                    ),
                    "source_sha256": fact.get(
                        "source_sha256"
                    ),
                },
                source_identifier=fact_id,
                source_hash=fact.get("source_sha256"),
                references=[
                    reference(
                        fact_record,
                        "DERIVED_FROM",
                    )
                ],
            )

    binding_process = add_record(
        category="PROCESS",
        payload={
            "process_stage": "POLICY_BINDING",
            "module_output": binding_result,
        },
        source_identifier="policy_binding",
        references=[
            reference(
                policy_record,
                "REFERENCES",
            ),
            *[
                reference(record, "REFERENCES")
                for record in fact_records
            ],
        ],
    )

    # 4. Machine Vigilance evaluation records

    evaluation_records = []

    for evaluation in evaluation_result["evaluations"]:
        verify_transaction(evaluation)

        evaluation_id = require_identifier(
            evaluation.get("evaluation_id"),
            "evaluation_id",
        )

        references = [
            reference(
                policy_record,
                "BASED_ON",
            )
        ]

        for fact_id in evaluation.get(
            "evidence_references",
            [],
        ):
            references.append(
                native_reference(
                    "FACT",
                    fact_id,
                    "BASED_ON",
                )
            )

        for dependency_id in evaluation.get(
            "dependency_evaluation_ids",
            [],
        ):
            references.append(
                native_reference(
                    "EVALUATION",
                    dependency_id,
                    "BASED_ON",
                )
            )

        evaluation_record = add_record(
            category="EVALUATION",
            payload=evaluation,
            source_identifier=evaluation_id,
            source_version=evaluation[
                "evaluation_configuration_version"
            ],
            references=references,
            native_key=(
                "EVALUATION",
                evaluation_id,
            ),
        )

        evaluation_records.append(
            evaluation_record
        )

    # 5. Decision-State

    decision = evaluation_result["decision"]

    verify_transaction(decision)

    decision_id = require_identifier(
        decision.get("decision_id"),
        "decision_id",
    )

    decision_record = add_record(
        category="DECISION_STATE",
        payload=decision,
        source_identifier=decision_id,
        references=[
            native_reference(
                "EVALUATION",
                evaluation_id,
                "BASED_ON",
            )
            for evaluation_id in decision[
                "evaluation_references"
            ]
        ],
        native_key=(
            "DECISION_STATE",
            decision_id,
        ),
    )

    # 6. Authority

    authority = evaluation_result["authority"]

    verify_transaction(authority)

    authority_id = require_identifier(
        authority.get("authority_record_id"),
        "authority_record_id",
    )

    authority_references = [
        native_reference(
            "DECISION_STATE",
            authority["decision_id"],
            "APPLIES_TO",
        )
    ]

    for item in authority[
        "authority_evaluation_references"
    ]:
        authority_references.append(
            native_reference(
                "EVALUATION",
                item["evaluation_id"],
                "BASED_ON",
            )
        )

    authority_record = add_record(
        category="AUTHORITY",
        payload=authority,
        source_identifier=authority_id,
        references=authority_references,
        native_key=(
            "AUTHORITY",
            authority_id,
        ),
    )

    evaluation_process = add_record(
        category="PROCESS",
        payload={
            "process_stage": "MACHINE_VIGILANCE",
            "module_output": evaluation_result,
        },
        source_identifier="evaluate_requirements",
        references=[
            reference(
                binding_process,
                "DERIVED_FROM",
            ),
            *[
                reference(record, "REFERENCES")
                for record in evaluation_records
            ],
            reference(
                decision_record,
                "REFERENCES",
            ),
            reference(
                authority_record,
                "REFERENCES",
            ),
        ],
    )

    # 7. Execution

    execution_evidence = execution_result[
        "execution_evidence"
    ]

    verify_transaction(execution_evidence)

    execution = execution_evidence["execution"]

    verify_transaction(execution)

    execution_id = require_identifier(
        execution.get("execution_id"),
        "execution_id",
    )

    execution_record = add_record(
        category="EXECUTION",
        payload=execution,
        source_identifier=execution_id,
        references=[
            native_reference(
                "DECISION_STATE",
                execution["decision_id"],
                "ENFORCES",
            ),
            native_reference(
                "AUTHORITY",
                execution["authority_record_id"],
                "AUTHORIZED_BY",
            ),
        ],
        native_key=(
            "EXECUTION",
            execution_id,
        ),
    )

    # 8. Outcome

    outcome = execution_evidence["outcome"]

    verify_transaction(outcome)

    outcome_id = require_identifier(
        outcome.get("outcome_id"),
        "outcome_id",
    )

    outcome_record = add_record(
        category="OUTCOME",
        payload=outcome,
        source_identifier=outcome_id,
        references=[
            native_reference(
                "EXECUTION",
                outcome["execution_id"],
                "RESULTS_FROM",
            ),
            native_reference(
                "DECISION_STATE",
                outcome["decision_id"],
                "REFERENCES",
            ),
            native_reference(
                "AUTHORITY",
                outcome["authority_record_id"],
                "REFERENCES",
            ),
        ],
        native_key=(
            "OUTCOME",
            outcome_id,
        ),
    )

    # 9. Preserve the complete execution pipeline output

    add_record(
        category="PROCESS",
        payload={
            "process_stage": "EXECUTION_BOUNDARY",
            "module_output": execution_result,
        },
        source_identifier="execution_pipeline",
        references=[
            reference(
                evaluation_process,
                "DERIVED_FROM",
            ),
            reference(
                execution_record,
                "REFERENCES",
            ),
            reference(
                outcome_record,
                "REFERENCES",
            ),
        ],
    )

    # 10. Transaction lifecycle status

    disposition = execution.get(
        "execution_disposition"
    )

    execution_status = execution.get(
        "execution_status"
    )

    intervention_required = execution.get(
        "human_intervention_required"
    )

    terminal = (
        (
            disposition == "ALLOW"
            and execution_status == "COMPLETED"
        )
        or (
            disposition == "DENY"
            and execution_status == "NOT_STARTED"
        )
        or (
            disposition == "STOP"
            and execution_status == "SAFE_STATE"
        )
    )

    if terminal and intervention_required is False:
        transaction = close_dse_transaction(
            transaction
        )

    return transaction
