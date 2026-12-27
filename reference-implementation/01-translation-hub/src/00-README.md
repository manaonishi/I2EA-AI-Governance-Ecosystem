# Translation Hub — Policy Change Management Tools

## 1. Overview

This directory contains reusable Python tools that demonstrate how structured, machine-readable policies can support continuous policy maintenance and change management within the I2EA Translation Hub.

The tools demonstrate two fundamental functions:

- Structural detection of changes between policy versions.
- Identification of potentially affected policies through explicit policy relationships.

Both functions use deterministic processing and do not require an AI model.

These tools are not specific to Project Sakura. They can be reused with other policy sets that follow the supported machine-readable policy structure.

## 2. Purpose and Design Rationale

The transformation of human-readable policies into machine-readable representations requires an initial investment in interpretation, structuring, identification, relationship management, and human validation.

However, this investment should not be treated as a one-time implementation cost.

Once policies have been structured and assigned stable identifiers, the resulting representations can be reused throughout the policy lifecycle, including policy revision, dependency analysis, evaluation configuration maintenance, and governance review.

The tools provided in this directory demonstrate how such reuse can reduce repetitive manual work and support systematic identification of review requirements.

## 3. Available Tools

| File | Function |
|---|---|
| [policy_diff.py](./policy_diff.py) | Structural comparison of two versions of a machine-readable policy |
| [policy_impact_analysis.py](./policy_impact_analysis.py) | Identification of direct and indirect policy review candidates through reverse dependency analysis |

The impact analysis tool imports the policy loading and comparison functions from `policy_diff.py`.

Both files should therefore be maintained within the same directory.

## 4. Execution Environment

The tools require Python 3 and PyYAML.

Install PyYAML using:

```bash
python -m pip install PyYAML
```

The following execution examples assume that the current working directory is `01-translation-hub/`.

## 5. Structural Policy Change Detection

### 5.1 Function

`policy_diff.py` compares two versions of the same machine-readable policy.

The comparison uses the Policy ID to establish policy identity and Requirement IDs to identify individual requirements independently of their order within the policy document.

### 5.2 Comparison Scope

| Comparison Target | Detection Scope |
|---|---|
| Policy ID | Confirmation that both documents represent the same policy |
| Version | Changes in policy version |
| Policy Purpose | Changes in the stated purpose |
| Definitions | Structural changes in the definitions attribute |
| Applicability | Structural changes in the applicability attribute |
| Requirements | Added, removed, or modified requirements |
| Related Policies | Added, removed, or modified relationship records |
| Source | Changes in source document references and associated version information |
| Validation | Changes in validation-related attributes |
| Other Attributes | Added, removed, or modified policy attributes |

Requirements are compared individually using their stable Requirement IDs.

Policy relationships are identified using a combination of the referenced Policy ID and the relationship type. A change in relationship type is therefore represented as the removal of the previous relationship and the addition of the new relationship.

Other policy attributes are compared at the attribute level, retaining their previous and updated values.

### 5.3 Input

The tool requires two YAML files:

- The previous version of a machine-readable policy.
- The updated version of the same machine-readable policy.

Both files must contain the same Policy ID.

### 5.4 Execution

```bash
python src/policy_diff.py old_policy.yaml new_policy.yaml
```

The file names above are illustrative placeholders and should be replaced with the actual file paths.

### 5.5 Output

The tool produces a JSON result containing:

- Policy ID.
- Previous and updated policy versions.
- Added, removed, and modified requirements.
- Changes in explicit policy relationships.
- Changes in other policy attributes.
- Previous and updated values, where applicable.
- An indication of whether human review is required.

The result can be retained for subsequent review and used as an input to further change management processes.

To save the result to a file:

```bash
python src/policy_diff.py old_policy.yaml new_policy.yaml > policy_diff_result.json
```

### 5.6 Interpretation

Structural change detection identifies differences in the machine-readable representation.

It does not determine whether a detected change modifies the normative meaning of the policy.

Conversely, the absence of a detected structural change does not independently establish that the machine-readable representation remains consistent with its human-readable source.

## 6. Policy Change Impact Analysis

### 6.1 Function

`policy_impact_analysis.py` identifies potentially affected policies by tracing explicit relationships recorded in machine-readable policy documents.

The tool performs reverse dependency analysis to identify policies that reference the changed policy, either directly or indirectly.

### 6.2 Input

The tool requires:

- The previous version of the changed policy.
- The updated version of the changed policy.
- A directory containing the machine-readable policy set within the analysis scope.

Each Policy ID must be unique within the supplied policy set.

The previous and updated versions should be maintained separately rather than stored together as active policies within the same policy set.

### 6.3 Execution

```bash
python src/policy_impact_analysis.py old_policy.yaml new_policy.yaml scenario/machine-readable-policies/
```

The first two arguments are illustrative file names and should be replaced with the actual paths to the policy versions being compared.

The third argument identifies the policy set used for dependency analysis.

### 6.4 Direct and Indirect Review Candidates

**Direct review candidates** are policies that explicitly reference the changed policy.

**Indirect review candidates** are policies connected to the changed policy through one or more intermediate referencing policies.

The tool traverses these relationships while preventing repeated traversal of previously visited policies, including circular relationships.

Relationships present before or after the policy change are retained within the analysis scope to reduce the risk of overlooking dependencies associated with removed or modified relationships.

### 6.5 Illustrative Example

Assume that the NDA Validity Policy (POL-005) is revised.

Within the Project Sakura policy set, the following policies explicitly reference POL-005:

| Policy ID | Policy Name | Review Candidate Type |
|---|---|---|
| POL-002 | Folder Access and Disclosure | Direct |
| POL-003 | Information Disclosure | Direct |
| POL-004 | External Recipient | Direct |

Policies referencing these policies may also be identified as indirect review candidates.

The identification of a review candidate does not establish that the corresponding policy must be revised. It indicates that the potential impact of the change should be examined.

### 6.6 Output

The tool produces a JSON result containing:

- Identification of the changed policy.
- Previous and updated policy versions.
- Structural policy comparison results.
- The number of policies within the analysis scope.
- Direct and indirect review candidates.
- Dependency depth and a representative dependency path.
- Policy relationship information.
- Unresolved policy references.
- Human review status.
- Explicit indicators of analysis limitations.

To save the result to a file:

```bash
python src/policy_impact_analysis.py old_policy.yaml new_policy.yaml scenario/machine-readable-policies/ > policy_impact_result.json
```

### 6.7 Unresolved References

A policy may reference another policy that is not included in the supplied policy set.

Such references are reported as unresolved references rather than silently excluded.

The absence of unresolved references indicates only that the explicit policy references examined by the tool can be resolved within the supplied policy set. It does not establish that all relevant policy relationships have been identified or recorded.

## 7. Policy Change Management Workflow

The tools support the following illustrative workflow:

1. Identify a change in the human-readable policy.
2. Review and update the corresponding machine-readable representation.
3. Maintain stable Policy IDs and Requirement IDs where the corresponding normative identities remain unchanged.
4. Assign appropriate version information.
5. Detect structural changes between the previous and updated representations.
6. Identify direct and indirect policy review candidates.
7. Assess semantic and operational impacts.
8. Review affected policies and downstream governance configurations.
9. Perform the required validation and approval procedures.
10. Release and distribute the approved policy version and associated configurations.
11. Retain historical versions and relevant change management evidence.

The tools provided in this directory primarily support Steps 5 and 6.

They do not replace the interpretation, validation, approval, or controlled release processes.

## 8. Deterministic and AI-Assisted Impact Analysis

Explicitly recorded policy relationships can be processed through deterministic dependency analysis.

However, not all relevant relationships can necessarily be identified through explicit references alone.

For example, a change in a policy definition, applicability condition, or organizational objective may affect another policy even when no direct relationship has been recorded.

AI-assisted semantic analysis may therefore be used to identify additional potential relationships and impact candidates.

Such analysis should complement, rather than replace, deterministic analysis and human review.

| Analysis Method | Primary Function |
|---|---|
| Deterministic structural comparison | Detection of recorded changes |
| Deterministic dependency analysis | Identification of explicitly connected policies |
| AI-assisted semantic analysis | Identification of potentially relevant implicit relationships |
| Human review | Confirmation of actual impacts and required actions |

AI-assisted semantic analysis is not implemented in the current tools.

## 9. Extension to Downstream Governance Components

Policy changes may affect not only other policies but also the governance configurations and operational controls derived from them.

Potential downstream impact targets include:

- Policy Tag Sets.
- Evaluation criteria and thresholds.
- Evaluation methods.
- Fact acquisition requirements.
- Approved Evaluation Configurations.
- Policy Binding configurations.
- Machine Vigilance configurations.
- Authority and execution control configurations.
- Decision-State Evidence (DSE) recording requirements.
- AIDOA classification and reporting requirements.

The identification of these impacts requires explicit traceability between policies, individual requirements, and downstream configurations.

The current implementation is limited to policy-level relationships.

Future extensions may support requirement-level dependencies and cross-component impact analysis through standardized identifiers and reference structures.

## 10. Historical Traceability and Change Control

Policy revisions must not overwrite the historical governance context associated with previous decisions and execution events.

Previous policy versions and associated approved configurations should remain identifiable and retrievable in accordance with applicable retention requirements.

Historical Decision-State Evidence must remain associated with the policy versions and configurations applicable at the time of the recorded decision or execution.

The change management tools do not modify the original policy files, historical evidence, or active governance configurations.

Their outputs support review and change control but do not constitute approval or authorization.

## 11. Current Implementation Scope and Limitations

The tools are illustrative reference implementations rather than production-ready policy management systems.

The current implementation provides:

- YAML policy loading.
- Basic policy identity checks.
- Structural comparison of policy attributes.
- Requirement-level change detection.
- Explicit policy relationship comparison.
- Reverse dependency analysis.
- Direct and indirect review candidate identification.
- Circular dependency protection.
- Unresolved reference reporting.
- Structured JSON output.

The following functions are outside the current implementation scope:

- Comprehensive schema and ontology validation.
- Semantic equivalence assessment.
- Automated discovery of implicit policy relationships.
- Comprehensive enumeration of all dependency paths.
- Requirement-level cross-policy impact analysis.
- Downstream governance configuration impact analysis.
- Automated policy revision.
- Validation and approval workflows.
- Controlled deployment and distribution of approved configurations.
- Production-grade security, integrity, and access control mechanisms.

The dependency analysis retains one representative shortest path for each identified review candidate rather than enumerating every possible relationship path.

The tools also treat structural changes in administrative attributes, including version and validation information, as review triggers. More granular change classification may be introduced in subsequent implementations.

## 12. Validation Status

The current tools are provided for architectural demonstration and further development.

Integration testing against the complete Project Sakura policy set, formal test coverage, and production-level validation remain to be completed.

Successful execution of the tools does not establish the completeness or correctness of the underlying policies, policy relationships, or governance configurations.

## 13. Fundamental Principle

The machine-readable representation of policies should support continuous governance throughout the policy lifecycle.

Its value extends beyond initial implementation to systematic maintenance, traceable revision, dependency management, and the reuse of previously validated governance information.

**Policy change detection and impact analysis support human governance. They do not replace human authority, validation, or approval.**
