
# 02. Policy Binding

## Overview

Policy Binding connects adopted machine-readable Policies
to the AI systems and operational environments to which
they apply.

It enables applicable Policies to be identified for
individual operational requests without relying on the
AI model to independently determine its own governance
requirements.

## Governance Configuration

Before operational use, authorized personnel configure
the governance environment, including:

- Target AI systems and AI functions
- Intended purposes and operational environments
- Applicable Policy Sets
- Available internal and external Fact sources
- Information access permissions
- Available evaluation methods
- Authority to adopt, modify, and approve Policies

These configurations establish the conditions under
which Policy Binding operates.

## Runtime Policy Binding

For an individual operational request, Policy Binding
supports:

1. Identification of applicable Policies.
2. Identification of applicable Policy versions.
3. Identification of required Facts.
4. Identification of applicable evaluation methods.
5. Association of the applicable Policies with the
   operational request.

The applicable Policies and associated information
requirements are provided to the relevant evaluation
and governance functions.

## Illustrative Scenario

Steve instructs an AI Agent to send a new product
document to Aoba by email.

The applicable Policies may include requirements
concerning:

- Unambiguous identification of the requested document
- Employee authority
- Document confidentiality and disclosure permissions
- NDA status and applicable disclosure scope
- Authorization of external email transmission

The required Facts may be obtained from:

| Information Source | Required Facts |
| --- | --- |
| Employee and authority management system | Employee identity and authority attributes |
| Document management system | Document identity, classification, and disclosure permissions |
| Business partner management system | Recipient identity and organizational attributes |
| Contract management system | NDA status, validity, and applicable scope |

The available information sources are configured in
advance, while the relevant Facts are identified and
obtained in relation to the individual operational
request.

## Separation of Responsibilities

Policy Binding is distinct from:

- Policy translation and repository management
- Fact acquisition
- Evaluation of compliance
- Decision-making and authorization
- Execution control

Policy Binding identifies the applicable governance
requirements. Evaluation and execution control are
performed by the corresponding architectural functions.

Both deterministic and AI-based evaluation methods
may be used within the governance environment.

## Traceability

The applicable Policy identifiers, Policy versions,
and relevant configuration information are associated
with the operational request to support Decision-State
Evidence (DSE).

## Related Components

- [Translation Hub](../01-translation-hub/)
- [Machine Vigilance](../03-machine-vigilance/)
- [Execution Boundary](../04-execution-boundary/)
- [Data Model](../05-data-model/)
- [AIDOA](../06-reporting-aidoa/)
- [Integrated Demo](../99-integrated-demo/)

## Development Status

This component is under development.

The initial reference implementation will demonstrate
selected Policy Binding mechanisms using a limited
set of AI functions, Policies, Fact sources, and
operational scenarios.

It does not represent an exhaustive or production-ready
implementation.

