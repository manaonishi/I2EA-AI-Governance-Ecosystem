# I2EA AI Governance Ecosystem

**Institution-to-Execution Architecture (I2EA)**

A proposed shared infrastructure for interoperable AI governance, connecting institutions, policies, technologies, execution controls, and assurance.

## Overview

I2EA explores how human-defined governance requirements can be connected to machine-readable policies, operational decisions, execution controls, evidence, monitoring, and assurance.

The architecture is designed to support interoperability across organizations, jurisdictions, and technical systems without requiring all participants to adopt identical internal processes.

I2EA is presented through four complementary architecture maps:

- **Technical Architecture Map:** The technical components and operational mechanisms connecting governance requirements to controlled execution, evidence, and monitoring.
- **Information Loop Map:** The information structures, processes, and relationships connecting facts, policies, evaluations, decisions, execution, and outcomes.
- **Organizational Governance Map:** The organizational structures and processes supporting governance, accountability, oversight, and operational control.
- **Societal Governance Map:** The institutional arrangements supporting governance, coordination, and oversight across jurisdictions and society.

Together, these maps illustrate how societal governance, organizational governance, information management, and technical implementation can operate as an interconnected architecture.

## Architecture Maps

| 01. Technical Architecture Map | 02. Information Loop Map |
| :---: | :---: |
| [![Technical Architecture Map](images/tech-map.SVG)](images/tech-map.SVG) | [![Information Loop Map](images/info-map.SVG)](images/info-map.SVG) |
| Technical implementation and execution controls | Information structures and operational flows |
| Publication: Coming Soon | [Research Paper on Zenodo](https://zenodo.org/records/25140594) |

| 03. Organizational Governance Map | 04. Societal Governance Map |
| :---: | :---: |
| [![Organizational Governance Map](images/o-gov-map.SVG)](images/o-gov-map.SVG) | [![Societal Governance Map](images/s-gov-map.SVG)](images/s-gov-map.SVG) |
| Organizational governance and accountability | Societal governance and institutional coordination |
| [Research Paper on Zenodo](https://doi.org/10.5281/zenodo.25074786) | [Research Paper on Zenodo](https://doi.org/10.5281/zenodo.25139715) |

*Click any image to view the full-size map.*

## Reference Implementation

The I2EA Reference Implementation explores how the
architecture can be translated into interoperable
technical components.

The initial implementation focuses on AI Agents and
Evaluation AI, using selected risk categories, policies,
and operational scenarios.

| Component | Scope |
| --- | --- |
| [00. Governance Configuration](reference-implementation/00-governance-configuration/) | Authorized scope, applicable policies, evaluation configurations, and execution requirements |
| [01. Translation Hub](reference-implementation/01-translation-hub/) | Policy representation and machine-readable translation |
| [02. Policy Binding](reference-implementation/02-policy-binding/) | Policy applicability and binding |
| [03. Machine Vigilance](reference-implementation/03-machine-vigilance/) | Evaluation and operational monitoring |
| [04. Execution Boundary](reference-implementation/04-execution-boundary/) | Authorization and execution control |
| [05. Data Model](reference-implementation/05-data-model/) | Information exchange, traceability, and Decision-State Evidence (DSE) |
| [06. Reporting and AIDOA](reference-implementation/06-reporting-aidoa/) | Classification, periodic reporting, expedited reporting, and development feedback |
| [99. Integrated Demo](reference-implementation/99-integrated-demo/) | End-to-end demonstration of governed AI execution |

The initial reference implementation is available in this repository for technical exploration and collaborative research. It includes code, configuration examples, data structures, and an integrated demonstration. Further development is ongoing.

### Try the Integrated Demo

The Project Sakura demo presents ten simulated cases covering permitted execution, refusal, hold, and emergency stop. It demonstrates the separation of evaluation from execution authorization, Decision-State Evidence (DSE) generation and persistence, evidence integrity and coverage checks, AIDOA mapping, and reporting and development feedback.

**[Run the Integrated Demo](reference-implementation/99-integrated-demo/)**

As of December 29, 2026, the reference implementation passed 635 unit tests and all ten demonstration cases. These results concern the tested revision and do not establish production readiness or regulatory compliance.

The initial implementation uses mock evaluation responses and simulated execution. It does not represent an exhaustive risk classification, a complete evaluation framework, or a production-ready governance system. Temporal validity checks for prior evaluations and authorization at execution time require further development.

### Architectural Overview

**Institution-to-Execution Architecture (I2EA): A Reference Architecture for AI Governance - Architectural Overview**

Mana Onishi (2026). Preprint. Published November 17, 2026.

[View on Zenodo](https://zenodo.org/records/24299798)

## Project Sakura

**Project Sakura** is a fictional organizational scenario developed to illustrate how I2EA governance concepts may operate in practical business situations.

It explores policy changes, authorization, information access, human oversight, execution controls, and governance-related incidents through a series of illustrated episodes.

The project provides an accessible introduction to the operational challenges addressed by I2EA.

| Resource | Description |
| --- | --- |
| [Project Sakura](projects/sakura/) | Overview of the fictional organizational scenario |
| [Comics](projects/sakura/comics/) | Six illustrated episodes introducing governance challenges |
| [Integrated Demo](reference-implementation/99-integrated-demo/) | Ten simulated cases demonstrating selected governance mechanisms |
| [Interactive Demos](https://i2ea.org/interactive%20demos/) | Three browser-based interactive demonstrations featuring Steve, Rachel, and Sophia |
| [Project Sakura on the I2EA website](https://i2ea.org/architecture/scenarios/) | Additional scenario materials |

[Explore all I2EA projects](projects/)

## Project Status

I2EA is an independent research initiative presenting a proposed reference architecture for AI governance.

The published materials are intended to support discussion, evaluation, technical exploration, and further development.

The architecture maps, research papers, and illustrative scenarios may be revised as the research progresses.

## Author

**Mana Onishi**  
Independent Researcher, AI Governance

ORCID: [0009-0002-8782-4012](https://orcid.org/0009-0002-8782-4012)

## License and Citation

Research papers, architecture maps, comics, scenarios, and explanatory materials are made available under the **Creative Commons Attribution 4.0 International (CC BY 4.0)** license, unless otherwise indicated.

Software, proof-of-concept implementations, names, logos, and other materials may be subject to separate terms.

- [License and Usage Terms](LICENSE.md)
- [Citation Information](CITATION.cff)

## I2EA Website

For more information about the architecture, its components, related research, and collaboration inquiries, visit the official I2EA website.

**[I2EA Official Website](https://i2ea.org/)**
