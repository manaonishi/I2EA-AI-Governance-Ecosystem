# DSE Architecture

This directory defines the architecture and
structural specifications of Decision-State
Evidence (DSE) within I2EA.

## Architecture Files

| File | Purpose |
|---|---|
| [01-dse-data-model.yaml](01-dse-data-model.yaml) | Conceptual data model, evidence categories, design requirements, and implementation status. |
| [02-dse-record-schema.json](02-dse-record-schema.json) | JSON Schema for individual DSE evidence records. |
| [03-dse-transaction-schema.json](03-dse-transaction-schema.json) | JSON Schema for transaction-level evidence management. |

## Architectural Principles

- Transaction-based evidence management.
- Preservation of original evidence and history.
- Explicit relationships between evidence records.
- Traceability of applicable policies and versions.
- Separation of evaluation, decision, authority,
  execution, and outcome.
- Explicit representation of missing evidence.
- Preservation of transactions regardless of
  execution success or failure.
- Separation of evidence validation from
  execution authorization.

## Evidence Assurance

The architecture distinguishes:

- Reference Integrity
- Evidence Completeness
- Evidence Coverage
- Persistence Integrity

These dimensions address distinct assurance
requirements and must not be treated as
interchangeable.

Evidence validation requirements are defined
separately in the [configuration directory](../config/).

Implementation functions are provided in the
[source directory](../src/).

## Implementation Status

The data model remains a draft specification
supported by a simulated reference implementation.

Implementation status, verification status,
and implementation limitations are documented
in the data model definition.

Independent validation and operational approval
have not been established.

## Related Documentation

- [05 Data Model](../README.md)
- [Project Sakura Scenario Data](../scenario/README.md)

---

I2EA: Institution-to-Execution Architecture

https://i2ea.org/
