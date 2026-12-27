# Machine-Readable Policies

## 1. Overview

This directory contains machine-readable representations of the
human-readable policies used in the Project Sakura reference
implementation.

The purpose of machine-readable policy representation is not merely
to convert natural language into a structured data format.

It is to establish a common, interpretable, reusable, and verifiable
representation of normative requirements that can be understood by
both humans and machines.

Machine-readable policies provide a structured foundation for
subsequent Policy Binding, Evaluation Design, Machine Vigilance,
and governed execution.

## 2. Fundamental Design Principles

### 2.1 Reduction of Unintended Ambiguity

Natural language policies may contain implicit assumptions,
undefined terminology, ambiguous conditions, and relationships
that are not explicitly documented.

Machine-readable representation shall clarify, to the extent
necessary:

- Policy terminology
- Applicable subjects and objects
- Applicable activities
- Scope of application
- Applicability conditions
- Normative requirements
- Permissions and prohibitions
- Exceptions
- Temporal requirements
- Responsible parties
- Relationships with other policies

The objective is to minimize unintended differences in policy
interpretation while preserving the scope of contextual judgment
intentionally permitted by the original policy.

Ambiguity that cannot be resolved through authoritative information
shall be referred to the relevant policy authority for clarification.

### 2.2 Preservation of Human Readability

Machine-readable policies shall remain understandable, inspectable,
and verifiable by humans.

The ability of machines to process a policy shall not replace
the ability of humans to understand its meaning, scope, requirements,
and intended purpose.

Future AI systems may use internal representations, communication
protocols, or processing formats that are not directly interpretable
by humans.

However, the normative information governing such systems shall
remain accessible in a human-interpretable form.

Machine-optimized representations, including compiled or binary
formats, may be used for operational processing, provided that
their correspondence with the human-validated policy representation
can be established and verified.

Human readability is therefore not merely a matter of technical
convenience. It is a fundamental requirement for maintaining
human governance over AI systems.

### 2.3 Preservation of Original Policy Meaning

Machine-readable representation shall preserve the normative
meaning and intended purpose of the original policy.

Structural clarification shall not introduce unauthorized:

- Additional requirements
- Additional restrictions
- Expanded permissions
- Exceptions
- Changes in authority
- Changes in policy scope

Where clarification requires a substantive policy decision,
the matter shall be referred to the relevant policy authority.

### 2.4 Preservation of Policy Purpose

Policy Purpose shall be retained separately from normative
requirements.

Policy Purpose provides the context necessary to understand why
a policy exists and what organizational or societal objectives
it is intended to achieve.

It may support context-sensitive evaluation, the interpretation
of permitted discretion, and the identification of alternative
courses of action.

However, Policy Purpose shall not independently authorize
departures from explicit normative requirements.

### 2.5 Separation of Applicability and Requirements

The conditions determining whether a policy or individual
requirement applies shall be distinguished from the conditions
that must be satisfied when it applies.

For example, a policy prohibiting external disclosure from
an internal-use folder applies when the relevant document
is stored in such a folder.

The applicability condition identifies the circumstances
under which the prohibition becomes relevant.

This separation supports consistent Policy Binding and prevents
requirements from being applied outside their intended scope.

### 2.6 Separation of Policy and Evaluation Methods

Machine-readable policies define what is required, permitted,
conditionally permitted, or prohibited.

They do not necessarily define how compliance with those
requirements shall be evaluated.

Evaluation methods may include:

- Deterministic rule-based checks
- Attribute comparisons
- Database verification
- Statistical methods
- Mathematical models
- AI-based semantic evaluation
- Human verification

Evaluation methods, criteria, and thresholds shall be separately
designed, validated, approved, and managed.

A new or improved evaluation method may be introduced without
changing the underlying policy, provided that the normative
requirements remain unchanged.

### 2.7 Separation of Evaluation and Operational Disposition

A normative requirement shall be distinguished from the
evaluation result and the subsequent operational disposition.

The identification of noncompliance does not, by itself,
determine whether a request shall be held, denied, or otherwise
processed.

Operational disposition shall be determined in accordance with
applicable policies and approved decision rules.

Machine-readable representation shall not introduce operational
disposition rules without an appropriate normative basis.

## 3. Policy Representation Format

The reference implementation uses YAML as its illustrative
machine-readable policy format.

YAML was selected because it supports structured data representation
while remaining relatively accessible to human readers.

The I2EA architecture is not dependent on YAML or any other
specific serialization format.

Alternative formats may be adopted, provided that they preserve
the required semantic structure, traceability, integrity,
and human interpretability.

The YAML structure used in this directory is an illustrative
reference implementation rather than a finalized universal
policy schema.

## 4. Common Policy Structure

Each machine-readable policy contains structured elements
representing its identity, normative content, relationships,
and validation status.

| Element | Description |
|---|---|
| policy_id | Unique identifier of the policy |
| policy_name | Human-readable policy name |
| version | Version of the machine-readable representation |
| source | Reference to the original human-readable policy |
| policy_purpose | Underlying objectives of the policy |
| definitions | Explicit definitions of relevant terminology |
| applicability | Subjects, objects, and activities within scope |
| requirements | Individual normative requirements |
| related_policies | Explicit relationships with other policies |
| validation | Human validation status |

### 4.1 Individual Requirement Structure

Individual requirements may contain the following elements.

| Element | Description |
|---|---|
| requirement_id | Unique identifier of an individual requirement |
| subject | Subject to which the requirement applies |
| object | Object governed by the requirement |
| activity | Activity governed by the requirement |
| modality | Normative nature of the requirement |
| applicability_condition | Conditions under which the requirement applies |
| condition | Conditions required to satisfy the requirement |
| temporal_requirement | Timing of the required condition or activity |
| responsible_party | Party responsible for fulfilling the requirement |
| description | Human-readable explanation of the requirement |

Not all elements are required for every normative requirement.

### 4.2 Normative Modalities

The reference implementation uses the following normative
modalities.

| Modality | Meaning |
|---|---|
| REQUIRED | An activity or condition is mandatory |
| PROHIBITED | An activity is not permitted |
| CONDITIONALLY_PERMITTED | An activity is permitted only when the applicable conditions are satisfied |

Conditional permission shall not be interpreted as unconditional
authorization.

Other applicable requirements, authority restrictions, and
execution conditions remain in effect.

### 4.3 Logical Conditions

Structured logical conditions may be used to represent
relationships between multiple requirements.

| Operator | Meaning |
|---|---|
| all_of | All specified conditions must be satisfied |
| any_of | At least one specified condition must be satisfied |

The logical relationship between conditions shall reflect the
meaning of the original policy.

An unresolved or unavailable condition shall not automatically
be interpreted as either satisfied or unsatisfied.

The treatment of such conditions shall be defined through
subsequent Evaluation Design and applicable decision rules.

## 5. Policy and Requirement Identification

Each policy is assigned a unique Policy ID.

Individual normative requirements are assigned separate
Requirement IDs.

This structure enables:

- Requirement-level policy references
- Identification of individual evaluation requirements
- Traceability between policies and evaluation results
- Identification of modified requirements
- Targeted impact analysis
- Targeted revalidation

Identifiers should remain stable across revisions where the
identity of the referenced policy or requirement is preserved.

Version information shall distinguish successive approved
representations.

Historical policy versions shall remain identifiable for
the reconstruction of previous decisions and execution events.

## 6. Relationships Between Policies

Policies may operate independently or in combination with
other policies.

A single business activity may be subject to multiple
normative requirements originating from different policies.

For example, external disclosure may require simultaneous
compliance with:

- Operational authority requirements
- Folder disclosure requirements
- Information disclosure requirements
- External recipient requirements
- NDA requirements
- Document identification requirements

Explicit policy relationships support the identification
of applicable requirements and potential dependencies.

However, a relationship between policies does not necessarily
mean that every requirement in both policies applies to
every transaction.

Runtime applicability shall be determined through Policy Binding.

Policy relationships shall not be interpreted as granting
precedence or overriding other requirements unless such
precedence is explicitly established.

## 7. Human Validation and Approval

Machine-readable policies may be generated or assisted by AI.

However, AI-generated interpretations shall be subject to
human validation before operational adoption.

Human validation shall confirm:

- Consistency with the original policy
- Preservation of Policy Purpose
- Accuracy of terminology and definitions
- Correctness of applicability conditions
- Completeness of normative requirements
- Accuracy of logical relationships
- Preservation of authorized discretion
- Absence of unauthorized restrictions or permissions
- Appropriateness of relationships with other policies

Validation of policy meaning shall be distinguished from
validation of evaluation methods and technical implementation.

The illustrative policies in this directory are marked
PENDING_HUMAN_VALIDATION.

They shall not be interpreted as formally approved
production policies.

## 8. Reusability and Operational Efficiency

The preparation of machine-readable policies requires
an initial investment in interpretation, clarification,
structuring, and human validation.

However, these activities do not need to be repeated for
every individual transaction.

Once validated and approved, machine-readable policies
may be reused across applicable transactions, AI systems,
business processes, and operational environments.

This reduces repeated interpretation work and supports
consistent application of normative requirements.

Reuse remains subject to policy scope, version validity,
applicable authority, and the requirements of the
operational environment.

The objective is to shift recurring interpretation and
configuration work toward controlled initial preparation
and subsequent change management.

## 9. Policy Change and Impact Analysis

Structured policy representations facilitate the identification
and management of policy changes.

When a policy is revised, its previous and revised
representations may be compared to identify:

- Added or removed requirements
- Modified conditions
- Changes in applicability
- Changes in definitions
- Changes in responsible parties
- Changes in temporal requirements
- Changes in policy relationships

Policy IDs, Requirement IDs, version information, and
explicit relationships support the identification of
potentially affected components.

These may include:

- Related policies
- Policy Binding configurations
- Evaluation criteria and methods
- Approved Evaluation Configurations
- Execution control configurations
- Validation and testing requirements
- Operational procedures

Explicit dependencies may be identified through deterministic
reference tracking.

AI-assisted analysis may additionally support the identification
of implicit or semantic relationships that are not explicitly
represented.

Neither method independently guarantees the completeness
of impact analysis.

The identified impact scope shall be reviewed by authorized
personnel before revised policies and affected configurations
are approved for operational use.

Illustrative policy comparison and impact analysis utilities
are intended to demonstrate this capability within the
reference implementation.

## 10. Scenario Policy Inventory

| Policy ID | File | Subject |
|---|---|---|
| POL-001 | 01-operational-authority.yaml | Operational authority |
| POL-002 | 02-folder-access-and-disclosure.yaml | Folder access and external disclosure |
| POL-003 | 03-information-disclosure.yaml | Information-level disclosure restrictions |
| POL-004 | 04-external-recipient.yaml | External recipient registration, authority, and management |
| POL-005 | 05-nda-validity.yaml | NDA conclusion, validity, scope, and management |
| POL-006 | 06-document-identification.yaml | Unique document identification and clarification |

These policies contain 19 individual normative requirements.

The policies are intentionally limited to the requirements
necessary to illustrate the Project Sakura scenario.

They do not constitute a comprehensive organizational
policy framework.

## 11. Relationship to Subsequent Components

Machine-readable policies provide normative information
for subsequent components of the I2EA architecture.

| Component | Role |
|---|---|
| Policy Binding | Identification of applicable policies and requirements |
| Evaluation Design | Definition and validation of evaluation criteria and methods |
| Machine Vigilance | Operational evaluation and continuous monitoring |
| Human Vigilance | Human review of unresolved evaluations and operational issues |
| Execution Boundary | Independent enforcement of authorized execution conditions |
| Decision-State Evidence | Preservation of policy references and associated evidence |
| AIDOA | Classification and analysis of recorded decision points and events |

Machine-readable policies shall not be confused with
transaction-specific facts, evaluation results, decision
records, or execution permissions.

Each of these elements has a distinct role within the
governance architecture.

## 12. Scope and Development Status

The policies in this directory demonstrate the structural
representation of selected organizational requirements.

Further development includes:

- Formal schema definition and validation
- Standardization of terminology and logical operators
- Mapping to authoritative information sources
- Policy Tag Set development
- Requirement-level evaluation references
- Version and dependency management
- Policy comparison utilities
- Policy change impact analysis
- Human validation and approval procedures

The current representations are not independently executable
policy enforcement programs.

Operational implementation requires subsequent configuration,
evaluation design, validation, authorization, and integration
with independent execution controls.

## 13. Fundamental Principle

Machine-readable policies shall make governance more precise,
consistent, reusable, and efficient without making governance
less understandable or less controllable by humans.

Machine readability shall strengthen human governance,
not replace it.
