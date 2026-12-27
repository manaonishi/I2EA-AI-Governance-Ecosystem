# Translation Hub — Test Scenario

## 1. Overview

This directory contains test materials for verifying the structural policy comparison and dependency-based impact analysis functions of the Translation Hub.

The test scenario demonstrates how a change to a machine-readable policy can be detected and how related policies can be identified as candidates for human review.

## 2. Test Materials

| File | Description |
|---|---|
| `05-nda-validity-v1.1.md` | Revised human-readable NDA policy for testing |
| `05-nda-validity-v1.1.yaml` | Corresponding machine-readable test policy |

These files are intended exclusively for testing.

They are not approved for operational use and do not replace the original Version 1.0 policy.

## 3. Test Scenario

The original NDA Validity policy (POL-005, Version 1.0) contains four requirements.

Version 1.1 introduces an additional requirement, R05:

> The validity of the NDA shall be reconfirmed immediately before external disclosure.

The existing requirements and explicit policy relationships remain unchanged.

## 4. Test Environment

- Python 3
- PyYAML

Install the required dependency:

    pip install pyyaml

Run the following commands from:

    reference-implementation/01-translation-hub/

## 5. Structural Policy Comparison

### Execution

    python src/policy_diff.py scenario/machine-readable-policies/05-nda-validity.yaml tests/05-nda-validity-v1.1.yaml

### Expected Results

- Addition of requirement R05 is detected.
- Existing requirements R01–R04 remain unchanged.
- Policy version and source information changes are detected.
- Existing policy relationships remain unchanged.
- Human review is identified as necessary.

### Verification Results

Independent execution review confirmed the successful detection of the additional requirement R05.

## 6. Dependency-Based Impact Analysis

### Execution

    python src/policy_impact_analysis.py scenario/machine-readable-policies/05-nda-validity.yaml tests/05-nda-validity-v1.1.yaml scenario/machine-readable-policies/

### Expected Results

| Policy ID | Policy Name | Expected Classification |
|---|---|---|
| POL-001 | Operational Authority | Not identified as a review candidate |
| POL-002 | Folder Access and Disclosure | Direct |
| POL-003 | Information Disclosure | Direct |
| POL-004 | External Recipient | Direct |
| POL-005 | NDA Validity | Changed policy |
| POL-006 | Document Identification | Indirect |

### Verification Results

Independent execution review confirmed the following results:

- Policies in scope: 6
- Direct review candidates: 3
- Indirect review candidates: 1
- Total review candidates: 4

The identified review candidates matched the expected dependency-based results.

## 7. Interpretation of Results

The identified policies are candidates for human review.

Their identification does not establish that:

- A related policy must be amended.
- An operational configuration must be changed.
- A semantic conflict exists.
- The revised policy is approved for operational use.

These determinations require further analysis and appropriate human review.

## 8. Scope and Limitations

The current test demonstrates:

- Structural policy change detection.
- Identification of direct policy dependencies.
- Identification of indirect policy dependencies.
- Reuse of explicitly recorded policy relationships.

The current test does not establish:

- Semantic equivalence between human-readable and machine-readable policies.
- Completeness of all policy relationships.
- Comprehensive schema validation.
- Semantic impact analysis.
- Impact analysis of downstream evaluation configurations.
- Production readiness or operational approval.

Further testing will be conducted as the remaining components of the Reference Implementation are developed and integrated.

## 9. Design Significance

Once policies and their relationships have been represented in a structured, machine-readable form, the same information can be reused for subsequent policy maintenance and dependency-based impact analysis.

The demonstrated comparison and dependency analysis functions are deterministic and do not require an AI model.

AI-assisted semantic analysis and human review may complement these functions where interpretation or contextual judgment is required.

This separation supports operational efficiency while preserving human governance and accountability.
