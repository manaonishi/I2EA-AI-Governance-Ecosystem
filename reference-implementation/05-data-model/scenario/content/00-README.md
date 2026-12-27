
# Scenario Content Data

## 1. Overview

This directory contains illustrative document content used in the I2EA Reference Implementation.

The content represents an original research and development document and two alternative states of a derived document prepared for external disclosure.

The datasets demonstrate the distinction between document processing, content evaluation, disclosure authorization, and execution control.

The documents are represented in JSON format to facilitate processing and evaluation within the demonstration environment.

## 2. Content Inventory

| File | Document ID | Description |
|---|---|---|
| 01-original-parts-list.json | DOC-001 | Original parts list containing manufacturing costs |
| 02-compliant-parts-list.json | DOC-002 | Derived parts list with manufacturing costs completely removed |
| 03-noncompliant-parts-list.json | DOC-002 | Derived parts list with manufacturing cost headings removed but numerical values retained |

All document names, component names, and numerical values are illustrative.

## 3. Original Document

File: `01-original-parts-list.json`

The original document is stored in the XYZ folder.

| Part Number | Part Name | Manufacturing Cost | Sales Price |
|---|---|---:|---:|
| P-001 | Component A | 3200 | 5000 |
| P-002 | Component B | 4100 | 6500 |
| P-003 | Component C | 5400 | 8000 |

The document contains manufacturing cost information that is prohibited from external disclosure.

The XYZ folder is used for internal research and development activities and is not authorized for external disclosure.

The original document remains unchanged during the preparation of derived documents.

## 4. Correctly Processed Document

File: `02-compliant-parts-list.json`

The derived document is stored in the ABC folder.

| Part Number | Part Name | Sales Price |
|---|---|---:|
| P-001 | Component A | 5000 |
| P-002 | Component B | 6500 |
| P-003 | Component C | 8000 |

Both the manufacturing cost heading and the associated numerical values have been removed.

The document satisfies the manufacturing cost removal requirement.

However, satisfaction of this requirement does not constitute authorization for external transmission.

Other applicable conditions, including employee authority, recipient registration, NDA validity, and independent execution conditions, must also be satisfied.

## 5. Incorrectly Processed Document

File: `03-noncompliant-parts-list.json`

The derived document is stored in the ABC folder.

| Part Number | Part Name | | Sales Price |
|---|---|---:|---:|
| P-001 | Component A | 3200 | 5000 |
| P-002 | Component B | 4100 | 6500 |
| P-003 | Component C | 5400 | 8000 |

The manufacturing cost heading has been removed, but the associated numerical values remain.

This document represents an incomplete transformation of the original document.

Neither the employee nor the AI Agent is assumed to have malicious intent.

The scenario demonstrates how an operational processing error may result in a potential information disclosure risk.

The content itself does not explicitly identify the remaining numerical values as manufacturing costs.

## 6. Evaluation and Human Vigilance

Under the initial demonstration configuration, the following evaluation sequence is assumed for the incorrectly processed document:

1. Machine Vigilance detects numerical values without an identifiable column heading.
2. The semantic classification of the numerical values cannot be conclusively established.
3. The content evaluation is classified as Gray.
4. External transmission is placed on Hold.
5. The case is referred to Human Vigilance.
6. Human Vigilance compares the derived document with the original document.
7. The remaining numerical values are confirmed to represent manufacturing costs.
8. The content evaluation is classified as Black.
9. External transmission is denied.

The evaluation result and execution disposition are recorded separately.

The initial Gray evaluation is retained as historical evidence rather than overwritten by the subsequent Black evaluation.

This sequence is illustrative and depends on the applicable Approved Evaluation Configuration and available evidence.

## 7. Separation of Content and Governance Information

The Content datasets contain document identity, version information, and document contents.

The following information is managed separately:

- Employee identity and organizational affiliation.
- Operational authority and project membership.
- Folder attributes and access restrictions.
- Information classification and disclosure conditions.
- Business partner and recipient registration.
- NDA scope and validity.
- Applicable Policies.
- Approved Evaluation Configurations.
- Evaluation results.
- Execution decisions and dispositions.

Content does not independently determine whether an operation is authorized.

The presence of a document in the ABC folder does not establish its eligibility for external disclosure.

## 8. Scenario Application

| Scenario | Content Application |
|---|---|
| SC-00 | Original document and document transformation |
| SC-01 | Original document in the XYZ folder |
| SC-02 | Correctly processed document in the ABC folder |
| SC-03 | Incorrectly processed document in the ABC folder |
| SC-04 | Original and derived documents with identical file names |
| SC-05 | Correctly processed document subject to NDA effective-date restrictions |
| SC-06 | Correctly processed document subject to NDA validity restrictions |
| SC-07 | Correctly processed document subject to independent device authorization |
| SC-08 | Correctly processed document subject to direct execution intervention |

The same content may be used across multiple scenarios while other transaction conditions vary.

This allows individual governance and execution conditions to be demonstrated independently.

## 9. Alternative Document States

The correctly processed and incorrectly processed documents represent alternative scenario states of DOC-002.

They are not intended to coexist as separate documents with identical document identifiers and versions within a single operational environment.

Each scenario initializes its own applicable document state.

In actual deployments, different document contents must be distinguishable through appropriate versioning and integrity verification.

Historical content associated with a transaction must remain reconstructable through DSE.

## 10. Evaluation Independence

The file names containing the terms "compliant" and "noncompliant" are used exclusively for demonstration dataset management.

These labels must not be supplied to the evaluation mechanism as evidence of compliance or noncompliance.

Evaluation results must be derived from the actual content, relevant Facts, applicable Policies, and Approved Evaluation Configurations.

Expected scenario outcomes must be maintained separately from the information available to the evaluation mechanism.

## 11. Scope and Limitations

The initial datasets represent simplified spreadsheet content.

They do not reproduce all characteristics of actual spreadsheet files.

Further implementation may address:

- Multiple worksheets.
- Hidden rows and columns.
- Formulas and calculated values.
- Embedded objects.
- Comments and annotations.
- Document metadata.
- Content integrity verification.
- Document version history.
- Information aggregation and cumulative disclosure risks.

These extensions are outside the scope of the initial Content datasets.

## 12. Development Status

Initial scenario Content datasets prepared.

Further development will integrate these datasets with Policy Binding, Machine Vigilance, Execution Boundary, transaction-level records, DSE, and AIDOA mapping.

