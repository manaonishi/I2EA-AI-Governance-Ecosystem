# 06 Reporting and AIDOA

## 1. Overview

This module provides a reference implementation of the reporting,
classification, and development feedback functions of I2EA
(Institution-to-Execution Architecture).

It connects Decision-State Evidence (DSE) to the following components:

- III: DSE-AIDOA Mapping
- D-4: Periodic Reporting
- D-5: Expedited Reporting
- D-3: Development Feedback

The implementation uses the Project Sakura scenario to demonstrate
how evidence generated through governed AI execution can support
continuous organizational governance.

The module does not authorize execution, determine actual regulatory
reporting obligations, or perform external reporting.

## 2. Position within I2EA

The reporting functions operate downstream of evidence generation
and execution control.

```mermaid
flowchart TD
    D1["D-1 Machine Vigilance"] --> I["I: Decision-State Evidence"]
    D2["D-2 Human Vigilance"] --> I
    II["II: Execution Boundary"] --> I
    I --> III["III: DSE-AIDOA Mapping"]
    I --> D4["D-4 Periodic Reporting"]
    I --> D5["D-5 Expedited Reporting"]
    III --> D4
    D5 --> D4
    D4 --> D3["D-3 Development Feedback"]
    D5 --> D3
    D3 --> R["Human Review and Controlled Change Management"]
```

This diagram represents the architectural relationships between
components. It does not imply that all upstream functions or human
review workflows have been fully implemented.

Reporting and development feedback remain separate from execution
authorization and execution control.

## 3. Architecture Definition

The architectural requirements are defined in:

- [Reporting and AIDOA Architecture](architecture/01-reporting-architecture.yaml)

The architecture establishes requirements for:

- Evidence traceability and preservation
- Classification and mapping
- Periodic reporting
- Expedited reporting
- Transaction reconciliation
- Event and report counting
- Development feedback
- Configuration management
- Independent validation and approval

The architecture remains in DRAFT status.

The architectural requirements describe the intended system and
should not be interpreted as confirmation that every requirement
has been implemented.

## 4. Research Status of AIDOA

AIDOA is currently at an early conceptual stage of research.

The classification structure, terminology, dictionary codes,
classification criteria, and mapping rules provided in this module
are provisional and specific to the Project Sakura reference scenario.

They do not constitute a finalized or independently validated
classification standard.

The primary purpose of this reference implementation is to
demonstrate how a version-controlled classification dictionary
can be connected to DSE, reporting, and development feedback
without modifying the original evidence.

Further research is required, including:

- Cross-industry case studies
- Review of classification definitions and boundaries
- Assessment of classification consistency
- Expert review
- Independent validation
- Evaluation of industry-specific extension requirements

The architecture is designed to support dictionary replacement
and extension without requiring a fundamental redesign of the
underlying evidence model.

This design objective has not yet been independently validated.

## 5. AIDOA Classification Dictionary

The provisional dictionary is provided in:

- [AIDOA Sample Dictionary](dictionary/01-aidoa-sample-dictionary.yaml)

The dictionary contains five classification axes.

| Axis | Classification subject |
|---|---|
| ACT | Activity |
| RSK | Risk |
| EVL | Evaluation |
| EXC | Execution |
| VIG | Vigilance |

These axes represent different analytical dimensions of a transaction
and its associated evidence.

### 5.1 Activity Classification

The activity classification includes the following provisional
categories:

- Instruction
- Inference
- Selection
- Authorization
- Execution
- Outcome

Activity classification is based on available evidence.

The existence of a transaction does not establish that every
activity category occurred.

### 5.2 Risk Classification

Risk classification identifies relevant risk categories independently
of whether the corresponding adverse event has occurred.

Risk identification does not establish:

- Risk realization
- Severity
- Likelihood
- Impact scope
- Event significance
- Reporting obligations

These attributes require separate assessment.

### 5.3 Evaluation Classification

Evaluation classification preserves the I2EA evaluation states:

- WHITE
- GRAY
- BLACK

An evaluation state does not establish the correctness of the
evaluation itself.

The correctness of an evaluation requires separate assessment.

### 5.4 Execution Classification

Execution classification preserves the execution dispositions:

- ALLOW
- HOLD
- DENY
- STOP

Execution disposition, execution status, actual outcome, and the
correctness of the execution control are distinct attributes.

For example, a STOP disposition does not establish that a safe
state has been successfully achieved.

### 5.5 Vigilance Classification

The provisional vigilance classification includes:

- Deviation
- Signal
- Incident

Vigilance classification requires supporting evidence and applicable
assessment criteria.

A BLACK evaluation, STOP disposition, or identified risk does not
automatically establish a deviation, signal, or incident.

## 6. DSE-AIDOA Mapping

The mapping configuration is provided in:

- [DSE-AIDOA Mapping Configuration](config/01-dse-aidoa-mapping.yaml)

The implementation is provided in:

- [Configuration Validation](src/validate_aidoa_configuration.py)
- [DSE-AIDOA Mapping](src/dse_aidoa_mapping.py)

The mapping implementation supports three methods:

| Method | Description |
|---|---|
| DIRECT | Classification based on explicitly recorded source values |
| RULE_BASED | Classification based on configured evidence conditions |
| ASSESSMENT_BASED | Classification based on supplied assessment information |

Mapping results distinguish:

- MAPPED
- UNMAPPED
- UNDETERMINED

Missing or insufficient evidence must not be converted into an
unsupported positive classification.

Multiple classification codes may be associated with a single
transaction.

Mapping results retain references to source evidence and applicable
dictionary and mapping configuration versions.

The mapping implementation does not independently establish the
substantive correctness or authenticity of supplied assessments.

Configuration validation checks structural and internal consistency
requirements. It does not constitute independent validation or
approval of the classification criteria.

## 7. D-4 Periodic Reporting

The implementation is provided in:

- [Periodic Reporting](src/periodic_reporting.py)

Periodic reporting aggregates available transaction evidence,
evaluation results, execution results, classification results,
and supplied expedited reporting information.

### 7.1 Reporting Scope

The reporting architecture covers both successful and unsuccessful
transactions.

Its intended scope includes:

- Completed transactions
- Held transactions
- Denied transactions
- Interrupted transactions
- Failed transactions
- Cancelled transactions
- Unresolved transactions
- Transactions without execution

Evaluation reporting includes WHITE, GRAY, and BLACK evaluations,
as well as unresolved evaluations, non-applicable evaluations,
and evaluation errors.

The reference implementation aggregates the records supplied
within its supported data model and reporting scope.

### 7.2 Transaction Reconciliation

The fundamental transaction reconciliation principle is:

```text
Received Transactions
    = Closed Transactions + Open Transactions
```

For a reporting period:

```text
Opening Open Transactions
    + Newly Received Transactions
    = Transactions Closed During the Period
    + Closing Open Transactions
```

Period reconciliation requires appropriate handling of transaction
history, reopening, scope changes, and other relevant exceptions.

The current reference implementation provides reconciliation
based on supplied transaction snapshots.

Historical opening and closure counts may be estimated from
available timestamps and transaction states.

A balanced supplied dataset does not establish that all actual
transactions have been recorded.

Independent intake coverage verification remains a separate
assurance requirement.

### 7.3 Counting Principles

The reporting architecture distinguishes the following counting units:

- Transactions
- Activity occurrences
- Evaluation occurrences
- Execution occurrences
- Risk classifications
- Vigilance events
- Mapping records
- Expedited reports
- Usage or exposure

These counting units must not be treated as interchangeable.

Multiple classification codes associated with one transaction
do not establish the existence of multiple transactions.

Multiple reports associated with one event do not establish
the existence of multiple events.

The reference implementation also distinguishes period-based
record aggregation from classification aggregation based on
selected transaction snapshots.

### 7.4 Usage and Exposure

Transaction counts alone do not necessarily provide an appropriate
denominator for risk or event frequency calculations.

A valid denominator requires an explicit definition of:

- Usage or exposure
- Applicable population
- Measurement unit
- Reporting period
- Corresponding numerator

The current reference implementation does not calculate
exposure-based rates.

Unavailable denominator information is explicitly identified
rather than replaced with an unsupported estimate.

## 8. D-5 Expedited Reporting

The implementation is provided in:

- [Expedited Reporting](src/expedited_reporting.py)

Expedited reporting supports the assessment and documentation
of potentially significant events.

Candidate events may originate from:

- Machine Vigilance
- Human Vigilance
- Execution Boundary
- DSE validation
- External event information

Reportability is assessed using supplied criteria and
supporting assessment information.

The implementation distinguishes:

- REPORTABLE
- NOT_REPORTABLE
- UNDETERMINED

A BLACK evaluation or execution failure alone does not establish
a reporting obligation.

The implementation supports initial and follow-up reports,
shared event identifiers, report versioning, evidence references,
and unresolved information.

Applicable reporting deadlines may be supplied as input.

The implementation does not independently determine statutory
deadlines or verify the legal applicability of reporting criteria.

It does not perform actual external submission, escalation,
or independent human review.

Expedited reporting does not authorize execution or emergency
intervention.

Emergency execution control remains the responsibility of
the Execution Boundary.

## 9. Relationship between Periodic and Expedited Reporting

Periodic reporting and expedited reporting serve different purposes.

Expedited reporting supports the timely assessment and documentation
of potentially significant individual events.

Periodic reporting supports the aggregation and review of
transactions, evaluations, execution results, and event information
over a defined reporting period.

Neither reporting function replaces the other.

The reference implementation supports the inclusion of supplied
expedited reports in periodic reporting.

Reports associated with the same event are linked through
shared event identifiers and report version information.

Event counts and report counts are maintained separately.

The aggregation also distinguishes:

- Newly detected events
- Events carried forward from previous periods
- Reports generated during the reporting period
- Latest supplied event information available at the reporting cutoff
- Incomplete supplied report history

The implementation does not independently establish the completeness
or authenticity of the supplied report history.

## 10. D-3 Development Feedback

The implementation is provided in:

- [Development Feedback](src/development_feedback.py)

Development Feedback uses periodic and expedited reporting
information to identify candidates for further investigation
and potential improvement.

Potential improvement targets include:

| Target | Subject |
|---|---|
| AI_MODEL | AI model |
| EVALUATION_METHOD | Evaluation method |
| EVALUATION_THRESHOLD | Evaluation threshold |
| POLICY | Applicable policy |
| AUTHORITY | Authority configuration |
| BUSINESS_PROCESS | Organizational business process |
| USER_TRAINING | User education and training |
| EXECUTION_CONTROL | Execution control |
| EVIDENCE_MANAGEMENT | Evidence management |

Repeated BLACK evaluations do not necessarily indicate poor
AI performance.

Possible explanations include:

- Inappropriate or outdated policy requirements
- Changes in the external environment
- Changes in organizational activities
- Insufficient user training
- Business process deficiencies
- Evaluation errors
- Improved detection capabilities

A correctly functioning evaluation system may identify a growing
number of non-compliant activities.

Such observations may justify a review of the applicable policy,
rather than a modification of the AI model.

However, evaluation frequency alone does not establish causation
or justify relaxation of policy requirements.

The reference implementation generates improvement candidates
using supplied thresholds, reporting findings, and event information.

It does not establish confirmed causes, determine final corrective
actions, or authorize changes.

All actual changes require appropriate human review, validation,
approval, and controlled change management.

## 11. Evidence Assurance and Preservation

The reporting architecture distinguishes four evidence assurance
dimensions:

- Reference integrity
- Evidence completeness
- Evidence coverage
- Persistence integrity

These dimensions address different assurance questions.

Valid references do not establish complete evidence.

Complete evidence for a recorded transaction does not establish
complete coverage of all actual transactions.

Persistence integrity does not establish substantive correctness
of the recorded information.

The reporting functions preserve references to available source
evidence and disclose relevant limitations.

The current implementation does not independently authenticate
all supplied evidence, assessments, or reporting information.

Persistent storage of mapping history, report history, and
development feedback records remains outside the implemented
scope of this module.

## 12. Implementation Structure

```text
06-reporting-aidoa/
├── README.md
├── architecture/
│   └── 01-reporting-architecture.yaml
├── dictionary/
│   └── 01-aidoa-sample-dictionary.yaml
├── config/
│   └── 01-dse-aidoa-mapping.yaml
├── src/
│   ├── validate_aidoa_configuration.py
│   ├── dse_aidoa_mapping.py
│   ├── periodic_reporting.py
│   ├── expedited_reporting.py
│   └── development_feedback.py
└── tests/
    ├── test_aidoa_configuration.py
    ├── test_dse_aidoa_mapping.py
    ├── test_periodic_reporting.py
    ├── test_expedited_reporting.py
    ├── test_development_feedback.py
    └── test_reporting_integration.py
```

The module depends on the upstream DSE reference implementation:

- [05 Data Model](../05-data-model/README.md)

## 13. Testing

Test modules are provided for:

- AIDOA dictionary and mapping configuration validation
- DSE-AIDOA mapping
- Periodic reporting
- Expedited reporting
- Development feedback
- Integration between reporting components

From the repository root, the reporting test suite can be
executed using:

```bash
python -m unittest discover \
  -s reference-implementation/06-reporting-aidoa/tests \
  -v
```

The integration test module can be executed separately using:

```bash
python -m unittest discover \
  -s reference-implementation/06-reporting-aidoa/tests \
  -p "test_reporting_integration.py" \
  -v
```

The tests address the behavior of the reference implementation
under defined test conditions.

They do not constitute independent validation, regulatory
certification, or operational approval.

Full test suite verification remains subject to confirmation
against the final repository version.

## 14. Implementation Status and Limitations

| Component | Status |
|---|---|
| Reporting architecture | Draft |
| AIDOA sample dictionary | Provisional |
| AIDOA mapping configuration | Reference implementation |
| Configuration validation | Reference implementation |
| DSE-AIDOA mapping | Reference implementation |
| Periodic reporting | Reference implementation |
| Expedited reporting | Reference implementation |
| Expedited-to-periodic reporting integration | Reference implementation |
| Development feedback | Reference implementation |
| Separate reporting configuration | Partially implemented |
| Mapping and report history persistence | Not implemented |
| Operational human review workflow | Not implemented |
| Exposure-based rate calculation | Not implemented |
| Independent classification validation | Not completed |
| Operational approval | Not completed |

The reference implementation uses simulated Project Sakura
transactions and supplied assessment information.

It is not intended to serve as a production reporting system,
a finalized classification standard, or a regulatory compliance
certification mechanism.

Further implementation and validation are required before
operational deployment.

## 15. Operational Restrictions

The following restrictions apply throughout this module:

- No actual external reporting
- No regulatory submission
- No independent execution authorization
- No emergency intervention authorization
- No automatic policy modification
- No automatic evaluation threshold modification
- No automatic AI model modification
- No operational use authorization

Classification, reporting, and development feedback provide
information for governance.

They do not replace the authority, accountability, independent
review, and controlled decision-making required for governance.

## 16. Next Stage

The next stage connects the reference implementation components
within the integrated Project Sakura demonstration.

The demonstration is intended to illustrate the information flow
from user requests and policy application through evaluation,
execution control, evidence generation, classification,
reporting, and development feedback.

The integrated demonstration does not alter the operational
restrictions or validation requirements of the individual modules.
