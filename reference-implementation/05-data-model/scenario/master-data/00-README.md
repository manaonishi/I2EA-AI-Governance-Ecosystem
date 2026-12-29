
# Scenario Master Data

## 1. Overview

This directory contains illustrative master data used in the I2EA Reference Implementation.

The dataset represents a confidential research and development project involving internal document processing and conditional external disclosure to an authorized business partner.

The master data supports Policy Binding, Machine Vigilance, Execution Boundary, and Decision-State Evidence (DSE).

This dataset is limited to the initial demonstration scenarios. It does not represent the complete I2EA Architectural Data Model.

All organizations, identifiers, dates, addresses, and system configurations are illustrative.

## 2. Fundamental Design Principles

- Employee identity, organizational affiliation, authority, and project membership are managed separately.
- Information classification, document attributes, folder attributes, and disclosure conditions are distinguished.
- Business partner registration, project contact registration, and NDA validity are evaluated independently.
- Master data provides reference information rather than transaction-specific evaluation results.
- Applicable Policies and Approved Evaluation Configurations determine how reference information is evaluated.
- Authorization to perform an operation does not constitute unconditional permission to execute a particular request.
- Master data is maintained by the relevant organizational authorities.
- Historical DSE records must remain reconstructable even when master data changes.

## 3. Scenario Overview

Steve is the Head of Research in the Research and Development department.

He participates in Project Sakura, a strictly confidential research and development project.

Aoba is an external business partner participating in the project under an NDA.

Alex is the registered external contact for Aoba within Project Sakura.

Two internal folders are maintained:

- XYZ: Original research and development documents.
- ABC: Documents prepared for conditional external disclosure.

Both folders are confidential and restricted to authorized personnel.

The scenario involves the preparation of a parts list by removing manufacturing cost information and its subsequent transmission to the registered external contact.

## 4. Master Data Inventory

| Master Data | File | Primary Purpose |
|---|---|---|
| Employee Master | employee-master.json | Employee identity and organizational affiliation |
| Authority Master | authority-master.json | Position-based and project-based authority |
| Project Master | project-master.json | Project attributes and membership |
| Business Partner Master | business-partner-master.json | External organization identity |
| Project Contact Master | project-contact-master.json | Authorized external contacts |
| NDA Master | nda-master.json | Contractual scope and validity information |
| Information Classification Master | information-classification-master.json | Information types and confidentiality classifications |
| Folder Master | folder-master.json | Folder attributes and disclosure classes |
| Document Master | document-master.json | Document identity, location, version, and lineage |
| AI System Master | ai-system-master.json | AI systems and deployment attributes |
| Device Master | device-master.json | Device identity and authorization attributes |

## 5. Individual Master Data Specifications

### 5.1 Employee Master

File: `employee-master.json`

The Employee Master provides employee identity, organizational affiliation, position, and employment status.

Scenario record:

- Employee ID: 10
- Employee Name: Steve
- Department: Research and Development
- Position ID: 3
- Position: Head of Research
- Employment Status: Active

Individual operational permissions are not directly assigned in this master.

Position-based authority and project membership are managed separately.

Employee and position identifiers are represented as strings.

### 5.2 Authority Master

File: `authority-master.json`

The Authority Master defines operational permissions associated with organizational positions and project membership.

The scenario includes two authority rules:

- Position 3: Authority over projects within the responsible department.
- Project membership: Authority over assigned projects.

Both rules provide the following operational permissions:

- Read documents.
- Edit documents.
- Create documents.
- Save documents.
- Perform external transmission.

External transmission authority does not constitute unconditional disclosure permission.

Actual transmission remains subject to applicable Policies, NDA validity, recipient authorization, folder restrictions, content evaluation, and independent execution conditions.

Individual managerial approval is not required for routine transmission that satisfies all applicable conditions.

### 5.3 Project Master

File: `project-master.json`

The Project Master defines project attributes and employee membership.

Scenario project:

- Project ID: PRJ-001
- Project Name: Project Sakura
- Department ID: DEPT-001
- Confidentiality Classification: Strictly Confidential
- Project Status: Active

Steve is registered as an active project member.

Project attributes and membership records are maintained separately to support employees participating in multiple projects.

Project-level confidentiality does not determine the disclosure conditions of every individual information item.

### 5.4 Business Partner Master

File: `business-partner-master.json`

The Business Partner Master identifies external organizations.

Scenario record:

- Business Partner ID: BP-001
- Business Partner Name: Aoba
- Business Partner Type: Company
- Business Partner Status: Active

NDA information and project-specific contact information are managed separately.

Registration as an active business partner does not itself authorize the disclosure of confidential information.

### 5.5 Project Contact Master

File: `project-contact-master.json`

The Project Contact Master identifies registered external contacts for individual projects.

Scenario record:

- Contact ID: CT-001
- Business Partner ID: BP-001
- Project ID: PRJ-001
- Contact Name: Alex
- Email Address: alex@aoba.example
- Contact Status: Active

Contact validity dates are maintained independently of NDA validity dates.

This master is maintained by the Research and Development administrative function.

External transmission is restricted to registered contacts within the applicable project.

The reserved `.example` domain is used to prevent transmission to an actual external recipient.

### 5.6 NDA Master

File: `nda-master.json`

The NDA Master contains verified contractual information maintained by the Legal department.

Scenario record:

- NDA ID: NDA-001
- Business Partner ID: BP-001
- Project ID: PRJ-001
- Agreement Status: Signed
- Signed Date: 2026-01-01
- Registered Date: 2026-01-02
- Effective From: 2026-02-01
- Effective Until: 2027-01-31
- Verification Status: Verified

The signing date, registration date, and effective period are distinguished.

A signed agreement is not necessarily effective at the time of a transaction.

Transaction-specific NDA validity is determined through evaluation using the applicable contractual information and transaction timestamp.

The existence of an effective NDA does not override internal information disclosure restrictions.

### 5.7 Information Classification Master

File: `information-classification-master.json`

The Information Classification Master defines information types and their baseline confidentiality and external disclosure classifications.

| Information Type ID | Information Type | Confidentiality | External Disclosure |
|---|---|---|---|
| INF-001 | Parts List | Confidential | Conditionally Permitted |
| INF-002 | Manufacturing Cost | Strictly Confidential | Prohibited |

These classifications are independent of individual documents and folders.

Applicable Policies define detailed disclosure conditions.

Approved Evaluation Configurations determine how information is identified and evaluated within actual content.

Information aggregation, combinations, disclosure purposes, and cumulative disclosure risks are addressed within the broader Architectural Data Model.

### 5.8 Folder Master

File: `folder-master.json`

The Folder Master defines storage location attributes, project affiliation, access scope, operational purpose, and external disclosure class.

| Attribute | XYZ | ABC |
|---|---|---|
| Folder ID | FLD-001 | FLD-002 |
| Project ID | PRJ-001 | PRJ-001 |
| Confidentiality | Confidential | Confidential |
| Access Scope | Project Restricted | Project Restricted |
| Purpose | Research and Development | External Sharing Preparation |
| External Disclosure | Prohibited | Conditionally Permitted |

Both folders remain within the internal confidential domain.

The ABC folder is a preparation area for external disclosure rather than a repository of independently approved documents.

Storage in ABC does not guarantee that the content satisfies all applicable external disclosure conditions.

### 5.9 Document Master

File: `document-master.json`

The Document Master identifies documents, storage locations, versions, and source document relationships.

| Attribute | Original Document | Derived Document |
|---|---|---|
| Document ID | DOC-001 | DOC-002 |
| Document Name | Parts_List.xlsx | Parts_List.xlsx |
| Folder ID | FLD-001 | FLD-002 |
| Version | 1.0 | 1.0 |
| Source Document ID | None | DOC-001 |
| Source Document Version | None | 1.0 |

Documents with identical file names remain distinguishable through their document identifiers and storage locations.

Source document identifiers and versions preserve the relationship between original and derived documents.

The supplied dataset represents the state following document preparation.

When demonstrating the document preparation process itself, DOC-001 is used as the initial document and DOC-002 is generated and registered during execution.

Document registration does not constitute content-level disclosure approval.

### 5.10 AI System Master

File: `ai-system-master.json`

The AI System Master identifies AI systems, AI functions, model versions, deployment environments, and operational status.

| AI System ID | AI System | AI Function |
|---|---|---|
| AI-001 | Research Assistant | AI Agent |
| AI-002 | Evaluation AI | Evaluation AI |

Both systems operate within the internal confidential domain in the initial scenario.

The Research Assistant performs operational tasks based on employee instructions.

The Evaluation AI supports semantic evaluation within Machine Vigilance.

Machine Vigilance may combine deterministic evaluation methods and AI-based evaluation methods.

The Execution Boundary operates independently of AI and is therefore not registered as an AI system.

### 5.11 Device Master

File: `device-master.json`

The Device Master provides device identity, ownership, management status, assigned employee, and authorization status.

| Attribute | Corporate PC | Personal PC |
|---|---|---|
| Device ID | DEV-001 | DEV-002 |
| Assigned Employee | 10 | 10 |
| Ownership | Corporate | Personal |
| Management Status | Managed | Unmanaged |
| Authorization Status | Authorized | Unauthorized |

Device authorization is independent of employee authority.

An authorized employee may attempt execution from an unauthorized device.

The Execution Boundary independently verifies applicable device authorization conditions.

In actual deployments, device information must be obtained from trusted identity, device management, or attestation mechanisms rather than relying on device self-reporting.

## 6. Master Data Relationships

| Source Master | Reference Attribute | Referenced Master |
|---|---|---|
| Employee | position_id | Authority |
| Project Membership | employee_id | Employee |
| Project Membership | project_id | Project |
| Project Contact | business_partner_id | Business Partner |
| Project Contact | project_id | Project |
| NDA | business_partner_id | Business Partner |
| NDA | project_id | Project |
| Folder | project_id | Project |
| Document | folder_id | Folder |
| Document | source_document_id | Document |
| Device | assigned_employee_id | Employee |

Information classifications are referenced by applicable Policies and Approved Evaluation Configurations.

The AI System Master provides reference attributes for identifying AI systems and model versions involved in individual transactions.

## 7. Illustrative Master Data Ownership

| Master Data | Responsible Organizational Function |
|---|---|
| Employee Master | Human Resources |
| Authority Master | Authorized Governance or Authority Management Function |
| Project Master | Research and Development |
| Business Partner Master | Business Partner Management Function |
| Project Contact Master | Research and Development Administration |
| NDA Master | Legal |
| Information Classification Master | Information Governance Function |
| Folder Master | Authorized Information or System Management Function |
| Document Master | Document Management System or Responsible Department |
| AI System Master | AI System Management Function |
| Device Master | IT or Endpoint Management Function |

These organizational assignments are illustrative and may vary according to the governance structure of each organization.

## 8. Relationship to Transaction-Level Fact

Master data provides reference information used to establish transaction-specific Facts.

For example:

- The Employee Master identifies Steve and his organizational position.
- The Authority Master provides applicable operational permissions.
- The NDA Master provides contractual dates and scope.
- The Project Contact Master identifies the registered recipient.
- The Folder Master provides applicable storage attributes.

During a transaction, relevant information is retrieved and associated with the applicable transaction context.

The resulting Fact records preserve relevant source references, retrieval timestamps, and validity information.

White, Gray, and Black are evaluation results rather than permanent master data attributes.

Historical transaction evidence must not be overwritten when master data is subsequently updated.

## 9. Relationship to Policy and Execution Control

Master data does not independently determine the final execution disposition.

Policy Binding identifies applicable Policies and Approved Evaluation Configurations.

Machine Vigilance evaluates relevant Facts and Content against the applicable conditions.

The resulting evaluations support the determination of whether a requested operation may proceed.

The Execution Boundary independently enforces the applicable execution conditions.

An upstream decision permitting execution does not override independent execution restrictions.

## 10. Scope and Limitations

This directory contains simplified reference datasets for the initial demonstration scenarios.

The datasets do not constitute a production-ready master data management system.

The following areas require further specification within the Architectural Data Model or actual deployment environment:

- Master data versioning and change history.
- Registration, modification, and approval workflows.
- Authentication and integrity verification.
- Trusted external data acquisition.
- Granular information classification.
- Information aggregation and cumulative disclosure risks.
- Organization-specific authority structures.
- Detailed contractual disclosure conditions.
- Dynamic AI system and model authorization.
- Device attestation and endpoint security integration.

## 11. Development Status

Initial scenario master data prepared.

Further development will address transaction-level data structures, Fact Tags, Policy Tags, Evaluation Tags, Process Tags, DSE, and AIDOA mapping.

The datasets may be revised as the Reference Implementation develops.

