# Project Sakura Scenario Data

This directory contains fictional scenario data
shared across the I2EA Reference Implementation.

## 1. Scenario Overview

Steve requests that an AI assistant send a parts
list to Alex at Aoba, an external business partner.

The request is subject to governance requirements
concerning employee authority, AI system authority,
project membership, information classification,
folder restrictions, document content, recipient
authorization, non-disclosure agreements, and
execution environment requirements.

Project Sakura demonstrates how these requirements
can be connected to governed AI execution and
Decision-State Evidence (DSE).

## 2. Directory Structure

| Directory | Purpose |
|---|---|
| [master-data/](master-data/) | Shared organizational and governance-related master data. |
| [content/](content/) | Original, compliant, and noncompliant document content. |

## 3. Master Data

The master data represents information concerning:

- Employees
- Authority
- Projects and project membership
- Business partners
- Contacts and recipients
- Non-disclosure agreements
- Information classification
- Folders
- Documents
- AI systems
- Devices

These data provide factual inputs for governance
evaluation within the reference scenario.

## 4. Document Content

The document content includes three representative
versions of the parts list:

| Version | Description |
|---|---|
| Original | Contains manufacturing cost information. |
| Compliant | Manufacturing cost information has been removed. |
| Noncompliant | The manufacturing cost column heading has been removed, but the underlying values remain. |

The noncompliant version illustrates why document
names, headings, and metadata alone may be
insufficient to establish disclosure compliance.

## 5. Relationship to Implementation Components

The scenario data support:

- Policy Binding
- Machine Vigilance
- Execution Boundary
- Decision-State Evidence

They also provide a foundation for subsequent
Reporting and AIDOA demonstrations.

The same scenario information is used to connect
governance requirements, factual information,
evaluation results, execution controls, and
recorded evidence.

## 6. Scope and Limitations

All scenario data are fictional and intended
exclusively for reference implementation,
testing, and educational demonstration.

Execution is simulated.

The scenario does not authorize actual external
disclosure or operational use.

Independent validation and operational approval
have not been established.

## 7. Related Documentation

- [05 Data Model](../README.md)
- [DSE Architecture](../architecture/README.md)

---

I2EA: Institution-to-Execution Architecture

https://i2ea.org/
