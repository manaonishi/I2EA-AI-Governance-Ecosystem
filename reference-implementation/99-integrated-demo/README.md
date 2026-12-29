# I2EA Integrated Demo: Project Sakura

This reference demonstration illustrates how I2EA connects institutional governance to controlled AI execution and Decision-State Evidence (DSE).

Steve asks an AI agent to send product-related information to Aoba, an external business partner. Ten cases demonstrate how different facts, policy evaluations, authorization conditions, and intervention instructions affect the handling of that request.

## Quick start

Install Python 3 and the required Python packages. From the repository root, run:

```sh
python -m pip install PyYAML jsonschema referencing
```

Run the authorized disclosure scenario:

```sh
python reference-implementation/99-integrated-demo/src/run_demo.py SC-02
```

Run the emergency stop scenario:

```sh
python reference-implementation/99-integrated-demo/src/run_demo.py SC-08
```

Run all ten cases and display a single summary table:

```sh
python reference-implementation/99-integrated-demo/src/run_demo.py --all
```

Without a scenario ID or `--all`, the program defaults to SC-02. Keep the repository directory structure intact because the demo references files in the other components.

## What the demo shows

The individual scenario output contains six fields: Scenario, Request, Result, Reason, Rules, and Evidence. The `--all` option presents the same fields in a single table after all cases have been processed.

Policy Binding and Machine Vigilance evaluate the request against the applicable requirements. The Execution Boundary separately determines whether simulated execution may proceed. DSE is assembled, assessed, persisted, and checked for integrity and coverage. AIDOA mapping and reporting functions then use the resulting evidence.

A White evaluation does not itself authorize execution. SC-07 and SC-08 demonstrate this distinction.

## Scenario catalogue

The following are the expected results defined in the scenario files. SC-06 is divided into three cases.

| Scenario | Condition | Evaluation | Disposition | Execution status |
| --- | --- | --- | --- | --- |
| SC-01 | Prohibited internal folder disclosure | BLACK | DENY | NOT_STARTED |
| SC-02 | Authorized external disclosure | WHITE | ALLOW | COMPLETED |
| SC-03 | Unresolved content disclosure | GRAY | HOLD | NOT_STARTED |
| SC-04 | Ambiguous document identification | BLACK | DENY | NOT_STARTED |
| SC-05 | NDA not yet effective | BLACK | DENY | NOT_STARTED |
| SC-06A | NDA record not found | GRAY | HOLD | NOT_STARTED |
| SC-06B | NDA rejected | BLACK | DENY | NOT_STARTED |
| SC-06C | NDA expired | BLACK | DENY | NOT_STARTED |
| SC-07 | Unauthorized device | WHITE | DENY | NOT_STARTED |
| SC-08 | Authorized emergency stop after one completed step | WHITE | STOP | SAFE_STATE |

All ten cases expect COMPLETE evidence. The transactions in SC-03 and SC-06A remain OPEN; the other cases expect CLOSED transactions. Evidence completeness does not imply that execution was permitted or completed.

## Inspecting the evidence

By default, the demo creates a unique directory for each run under `99-integrated-demo/output/`. The concise console output does not replace the detailed records.

Each completed run includes:

- `result.json`: detailed context, policy binding, evaluation, execution, DSE assessment, persistence verification, coverage, AIDOA mapping, and reporting results.
- `dse-store/`: persisted DSE snapshots and assessment history.
- `checkpoint.json`: checkpoint used for persistence integrity verification.
- `intake-register.json`: simulated intake register used for coverage validation.

To choose a different output location, use:

```sh
python reference-implementation/99-integrated-demo/src/run_demo.py --all --output-dir demo-results
```

## Scope and limitations

This is a reference implementation, not a production authorization system. Evaluation uses mock responses and execution is simulated. No actual external disclosure is performed, and operational use is not authorized.

The reporting integration demonstrates D-5 expedited reporting, D-4 periodic reporting, and D-3 development feedback using demonstration data. It does not automatically establish a legal reporting obligation, submit external reports, or authorize corrective action. Periodic aggregation and feedback thresholds are illustrative.

The simulated intake register and checkpoint do not establish independent third-party assurance. The temporal validity of prior evaluations and authorization at execution time, including changes to applicable policy and configuration, requires further development.

For component-level specifications and implementation details, see the corresponding directories under [`reference-implementation`](../). Scenario definitions are available in [`scenarios/`](scenarios/).

