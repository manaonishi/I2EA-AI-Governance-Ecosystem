# 03. Machine Vigilance

## Overview

Machine Vigilance performs machine-based evaluation
and continuous monitoring of AI-related operational
requests in accordance with applicable Policies.

It evaluates Facts against predefined evaluation
criteria, identifies unresolved conditions, and
supports the determination of appropriate operational
dispositions.

Machine Vigilance does not independently establish
Policies, modify evaluation criteria, or assume
authorization authority.

## 1. Evaluation Methods

Machine Vigilance supports multiple evaluation methods,
including:

- Deterministic rule-based evaluation
- AI-based semantic and contextual evaluation
- Evaluation of individual Facts
- Combined evaluation of multiple Facts
- Evaluation of temporal conditions
- Evaluation of changes in relevant Facts

The applicable evaluation methods and criteria are
defined through governance configuration and associated
with operational requests through Policy Binding.

Deterministic methods may be sufficient where
compliance can be established through explicit
conditions.

AI-based evaluation may be required where semantic
interpretation, contextual relationships, or
unstructured information must be evaluated.

## 2. Evaluation Structure

A single operational request may require multiple
individual evaluations.

Each evaluation is associated with the relevant:

- Transaction ID
- Evaluation ID
- Fact or combination of Facts
- Applicable Policy and version
- Evaluation criteria
- Evaluation method
- Evaluation result

Individual evaluation results are classified as:

| Result | Definition |
| --- | --- |
| White | Compliance established |
| Gray | Compliance cannot be conclusively determined |
| Black | Non-compliance established |

Individual evaluation results must not be aggregated
through simple majority voting or numerical averaging
unless such a method is explicitly defined by the
applicable Policy.

## 3. Combined Evaluation of Facts

The significance of an individual Fact may depend on
its relationship with other Facts.

Evaluation criteria may therefore include:

- Independent evaluation conditions
- Combined evaluation conditions
- Conditional dependencies
- Temporal conditions
- Exception conditions
- Non-compensable non-compliance conditions

A White evaluation of one condition does not
necessarily compensate for a Black evaluation of
another condition.

The relationships between evaluation conditions
must be defined through the applicable Policies
and evaluation criteria.

### Illustrative Example: Bank Account Application

Consider two applicants with a historical record
of improper bank account transfer.

| Fact | Applicant A | Applicant B |
| --- | --- | --- |
| Age at the time of the incident | Childhood | Adulthood |
| Time elapsed since the incident | 30 years | 1 year |
| Other active bank accounts | Yes | Yes |
| Subsequent transaction history | Long-term history without identified incidents | Limited period since the incident |

Although both applicants hold other active bank
accounts, the significance of this Fact differs
when evaluated in combination with the other Facts.

Under an illustrative Policy, Applicant A may
require individual assessment, whereas Applicant B
may be classified as non-compliant.

These examples illustrate evaluation structures
and do not represent actual banking regulations
or account-opening criteria.

## 4. Separation of Evaluation and Disposition

Evaluation results and operational dispositions
are distinct.

Evaluation results describe compliance with
applicable evaluation criteria.

Operational dispositions determine how the
operational request is handled under the
applicable Policy.

| Evaluation | Operational disposition |
| --- | --- |
| White / Gray / Black | Allow / Hold / Deny / Stop |

The relationship between evaluation results and
operational dispositions is determined by the
applicable Policy.

For example, an established procedural deficiency
may result in a Hold rather than a Deny if the
deficiency can be corrected.

## 5. Hold Management

A Hold may arise from different underlying
conditions.

### 5.1 Procedural Deficiencies and Pending Requirements

Examples include:

- Missing required documents
- Incomplete application information
- Pending approval
- Pending confirmation of required Facts

These conditions are generally addressed through
ordinary operational processes by the responsible
personnel or designated authorization authorities.

Machine Vigilance monitors the unresolved
conditions and initiates re-evaluation when the
relevant Facts are updated.

Such cases do not automatically require
intervention by Human Vigilance.

If a Hold remains unresolved beyond a predefined
period, Machine Vigilance notifies Human Vigilance
in accordance with applicable monitoring and
escalation conditions.

### 5.2 Substantive Evaluation Uncertainty

A Hold may also arise when the substantive
compliance of an operational request cannot
be conclusively determined through machine-based
evaluation.

Examples include:

- Ambiguous information
- Uncertain semantic interpretation
- Suspected disclosure of confidential information
- Complex relationships between multiple Facts
- Cases requiring individual assessment

Such cases are referred to Human Vigilance
in accordance with predefined referral criteria.

Human Vigilance performs the necessary assessment
without assuming the authorization authority
assigned to other organizational functions.

## 6. Illustrative Operational Scenario

Steve instructs an AI Agent to send a new product
document to Aoba by email.

The applicable evaluation conditions include:

- Unambiguous identification of the target document
- Employee authority
- Document confidentiality
- Permitted disclosure scope
- NDA status
- Compliance with external transmission requirements

The following scenarios illustrate selected
evaluation and disposition paths.

| Scenario | Evaluation | Disposition |
| --- | --- | --- |
| Target document cannot be uniquely identified | Black | Deny and request clarification |
| Document in the XYZ folder is not authorized for disclosure | Black | Deny |
| Document in the ABC folder is authorized and all other requirements are satisfied | White | Allow, subject to authorization |
| NDA approval is pending | Gray | Hold pending ordinary approval |
| NDA has been rejected | Black | Deny |
| Document contains unlabeled numerical information suspected to be manufacturing costs | Gray | Hold and refer to Human Vigilance |

In the pending NDA scenario, the responsible
authorization authority completes the ordinary
approval process.

In the suspected manufacturing cost scenario,
Human Vigilance assesses the substantive
compliance of the document.

The two scenarios have the same operational
disposition of Hold but require different
resolution processes.

## 7. Continuous Monitoring and Re-evaluation

Machine Vigilance monitors relevant changes
during the operational lifecycle.

These may include:

- Updates to relevant Facts
- Changes in approval status
- Changes in applicable Policies
- Expiration of evaluation validity periods
- Changes in authorization status
- Prolonged unresolved Hold conditions

Re-evaluation is performed in accordance with
predefined conditions.

Previous evaluation results are retained as
historical records rather than automatically
treated as permanently applicable determinations.

## 8. Monitoring of Evaluation Outcomes

Machine Vigilance supports the collection of
information required for Human Vigilance to
identify systematic evaluation problems.

These may include:

- Repeated unresolved evaluations
- Prolonged Hold conditions
- Changes in rejection rates
- Changes in referral rates
- Repeated substantive evaluation uncertainties
- Potentially excessive or insufficient application
  of evaluation criteria

AI implementation may result in more restrictive
or less restrictive operational outcomes than
previous human-based processes, even when the
underlying Policy has not changed.

Such differences may indicate deficiencies in
Policy translation, evaluation criteria, or
operational configuration.

Human Vigilance examines these outcomes and,
where appropriate, initiates improvement processes.

## 9. Traceability

Evaluation activities and subsequent changes
are associated with the relevant Transaction ID.

Decision-State Evidence (DSE) supports the
recording of:

- Relevant Facts and their sources
- Applicable Policy versions
- Evaluation criteria and methods
- Individual evaluation results
- Combined evaluation results
- Reasons for unresolved conditions
- Hold and referral histories
- Re-evaluation histories
- Subsequent decisions and operational outcomes

## 10. Separation of Responsibilities

Machine Vigilance remains distinct from:

- Policy formulation and adoption
- Policy translation
- Ordinary operational approval
- Human Vigilance
- Authorization
- Execution control

Machine Vigilance supports these functions
without replacing their assigned responsibilities.

## Related Components

- [01. Translation Hub](../01-translation-hub/)
- [02. Policy Binding](../02-policy-binding/)
- [04. Execution Boundary](../04-execution-boundary/)
- [05. Data Model](../05-data-model/)
- [06. AIDOA](../06-aidoa/)
- [99. Integrated Demo](../99-integrated-demo/)

## Development Status

This reference implementation explores selected
evaluation methods, monitoring mechanisms,
and operational scenarios.

It does not represent an exhaustive evaluation
framework or a production-ready governance system.
