
# 04. Execution Boundary

## Overview

The Execution Boundary (EB) is an independent enforcement mechanism that controls the execution of actions within the I2EA architecture.

While AI-based evaluation can accommodate diverse circumstances, complex information, and contextual uncertainty, it cannot guarantee the certainty of every individual evaluation.

The Execution Boundary therefore establishes an independent layer of deterministic control between decision-making and actual execution.

The Execution Boundary does not use AI.

Its primary objective is to ensure the reliable enforcement of predefined execution conditions, rather than to perform additional substantive evaluations or interpret applicable Policies.

Even when deficiencies exist in Policy evaluation design, or when Machine Vigilance and Human Vigilance fail to identify a risk, the Execution Boundary can prevent actions that violate independently established execution conditions.

However, its protective capability is limited to the conditions and technical boundaries that have been explicitly established.

---

## 1. Fundamental Design Principles

The Execution Boundary is based on the following principles:

- Complete separation from AI-based reasoning and inference.
- Priority of enforcement reliability over functional flexibility.
- Separation of substantive evaluation from execution control.
- Deterministic enforcement of predefined execution conditions.
- Independent enforcement of technical and operational boundaries.
- Prevention of unauthorized execution.
- Support for direct intervention by authorized parties.
- Traceability of execution control through Decision-State Evidence (DSE).

The Execution Boundary does not duplicate the substantive evaluations performed by Machine Vigilance or Human Vigilance.

It does not independently interpret Policies, assess the appropriateness of business activities, or resolve evaluation uncertainty.

The Execution Boundary cannot independently authorize an action that has not been authorized through the preceding governance processes.

However, it can prevent an otherwise authorized action from being executed when independent execution conditions are not satisfied.

---

## 2. Separation of Decision and Execution

Within I2EA, a Decision and the actual execution of an action are treated as distinct processes.

An Allow Decision does not, by itself, guarantee that execution will occur.

Execution requires both:

1. A valid Decision permitting the requested action.
2. Satisfaction of all applicable execution conditions enforced by the Execution Boundary.

These conditions may include technical restrictions, execution authority, mandatory waiting periods, independent verification results, final human approval, and the absence of an applicable Stop instruction.

The Execution Boundary does not override an upstream prohibition or independently convert a Deny Decision into an Allow Decision.

---

## 3. Core Functions

| Function | Description |
| --- | --- |
| Decision Enforcement | Enforces the disposition established through the preceding governance processes. |
| Technical Boundary Control | Enforces independently established technical execution conditions. |
| Mandatory Waiting Period | Prevents execution until a predefined waiting period has elapsed. |
| External Verification | Requires verification results from independent systems where applicable. |
| Final Human Approval | Requires approval from an authorized human before execution where applicable. |
| Direct Intervention | Enables authorized parties to directly prevent or interrupt execution. |
| Execution Monitoring | Enforces applicable execution conditions during ongoing execution where technically supported. |
| Evidence Recording | Records execution control information through Decision-State Evidence (DSE). |

These functions do not require AI-based reasoning.

---

## 4. Independent Execution Conditions

The Execution Boundary maintains execution conditions that are independent of the substantive evaluations performed by Machine Vigilance and Human Vigilance.

These conditions provide an additional protective layer against failures occurring in preceding governance processes.

Illustrative execution conditions include:

| Control Target | Illustrative Blocking Condition |
| --- | --- |
| AI Model | The model or model version is not authorized for the requested operation. |
| Device | The operation originates from an unauthorized device. |
| Security | An independent security mechanism reports malware or another predefined security violation. |
| Network | The operation attempts to use an unauthorized communication path. |
| Execution Authority | Required execution authority or approval is absent or invalid. |
| Waiting Period | A mandatory waiting period has not elapsed. |
| External Verification | A required independent verification has not been completed. |
| Final Human Approval | A required final approval has not been obtained. |
| Stop Instruction | An applicable and valid Stop instruction exists. |

The Execution Boundary does not need to implement all underlying verification or security functions internally.

Existing security mechanisms, identity management systems, enterprise systems, and other independent control mechanisms may provide the information necessary for enforcement.

The Execution Boundary verifies and enforces the required conditions without independently interpreting the substantive content of those verification processes.

---

## 5. Execution Dispositions

The Execution Boundary enforces four execution dispositions.

| Disposition | Execution Control |
| --- | --- |
| Allow | Permits execution when all applicable execution conditions are satisfied. |
| Hold | Temporarily prevents execution while maintaining the pending Transaction. |
| Deny | Prevents execution and terminates the current execution request. |
| Stop | Prevents execution or interrupts ongoing execution where technically possible. |

### 5.1 Allow

Execution is permitted only when a valid Allow Decision exists and all applicable execution conditions are satisfied.

An Allow Decision does not override independent technical restrictions, mandatory waiting periods, required approvals, or valid Stop instructions.

### 5.2 Hold

Hold maintains a Transaction in a pending state while preventing execution.

The same Transaction may subsequently proceed when the relevant outstanding conditions have been satisfied and execution is otherwise permitted.

Outstanding conditions may include:

- Unresolved substantive evaluations.
- Pending procedural requirements.
- Mandatory waiting periods.
- Pending independent verification.
- Pending final human approval.

The resolution of substantive uncertainty remains the responsibility of the relevant evaluation processes.

The Execution Boundary does not independently resolve such uncertainty.

### 5.3 Deny

Deny prevents execution and terminates the current execution request.

Where correction is possible, a revised request may be submitted through the appropriate governance processes.

The AI system must not independently modify the original request in order to circumvent a Deny disposition.

### 5.4 Stop

Stop prevents an action from being initiated or interrupts an ongoing action where technically possible.

A valid Stop instruction takes precedence over an existing Allow Decision.

Where an action has already been completed and cannot be reversed, recovery or corrective action must be handled through the relevant operational and organizational mechanisms.

---

## 6. Execution Authority and Final Human Approval

Execution authority and final human approval are distinct governance elements.

Where an individual or system already possesses valid authority to perform a particular operation, and the relevant evaluations establish compliance, an additional individual approval is not necessarily required.

However, an organization may establish specific conditions under which final human approval is mandatory before execution.

The Execution Boundary provides or integrates with a mechanism through which an authorized human can issue such approval.

The Execution Boundary verifies the required approval deterministically.

Final human approval is distinct from Human Vigilance.

Human Vigilance performs substantive evaluation and addresses unresolved evaluation uncertainty.

Final human approval represents the exercise of execution authority by an authorized party.

Completion of a Human Vigilance evaluation does not automatically constitute final execution approval.

---

## 7. Risk-Proportionate Execution Controls

AI-based evaluation cannot eliminate all uncertainty.

Accordingly, organizations may establish additional execution controls in proportion to the potential consequences of an erroneous or unauthorized action.

Such controls may include:

- Mandatory waiting periods.
- Independent verification by existing operational systems.
- Final human approval.
- Combinations of multiple independent execution conditions.

For example, an organization may establish different execution conditions for financial transfers according to their monetary value.

| Transaction Value | Illustrative Additional Execution Conditions |
| --- | --- |
| Below JPY 1 million | Standard execution conditions. |
| JPY 1 million or above | A mandatory waiting period of ten minutes and/or independent verification by a separate operational system. |
| JPY 10 million or above | Mandatory final human approval. |

These thresholds and conditions are illustrative and do not represent universal I2EA requirements.

The applicable thresholds, combinations of controls, and cumulative application of requirements must be established by the responsible organization.

The Execution Boundary does not independently determine acceptable risk levels or the economic appropriateness of additional controls.

### 7.1 Mandatory Waiting Period

A mandatory waiting period may be established independently of the substantive evaluation result.

Even when all applicable evaluations are White and the Decision is Allow, execution may remain on Hold until the required waiting period has elapsed.

During this period, authorized parties may review or stop the pending Transaction.

The expiration of the waiting period does not override other outstanding execution conditions.

### 7.2 Independent External Verification

An organization may require verification by an independent operational system before execution.

For example, a financial transfer may require verification against registered payment information maintained in an existing accounting or payment management system.

The Execution Boundary does not independently perform the underlying accounting evaluation.

It enforces the requirement that the necessary verification result must be obtained before execution.

---

## 8. Direct Intervention

The Execution Boundary supports direct intervention by authorized parties.

Direct intervention does not necessarily require modification of an applicable Policy or completion of a new substantive evaluation.

For example, if an authorized party identifies an erroneous financial transfer instruction after an Allow Decision has been issued, the relevant Transaction may be stopped directly before execution.

Illustrative intervention scopes include:

- Individual Transaction.
- Specific AI Model or model version.
- Specific device.
- Specific AI Function.
- Specific operational system.
- Broader execution environment.

The applicable intervention authority and permitted scope must be established in advance.

A Stop instruction remains effective in accordance with its authorized scope and applicable release conditions.

The original Decision and the subsequent intervention must remain separately traceable.

Direct intervention may be used for ordinary operational corrections as well as emergency situations.

Not every direct intervention constitutes a Red Alert.

Red Alert activation and emergency intervention requirements are governed by separately established conditions.

---

## 9. Control of Ongoing Execution

Execution control is not necessarily limited to the moment immediately preceding execution.

Where technically supported, applicable execution conditions may continue to be enforced during ongoing execution.

If a valid Stop instruction is issued, or an applicable execution condition ceases to be satisfied, the Execution Boundary may prevent further execution or interrupt the ongoing operation.

The technical feasibility of interruption depends on the nature of the action, the execution environment, and the available enforcement mechanisms.

The Execution Boundary does not guarantee the reversibility of completed actions.

---

## 10. Illustrative Operational Scenario

The following scenario continues the example involving Steve and the external business partner Aoba.

Steve requests that an AI Agent send new product information to Aoba.

The preceding governance processes evaluate the requested document, disclosure restrictions, NDA status, Steve's authority, and other applicable conditions.

| Scenario | Upstream Disposition | Execution Boundary |
| --- | --- | --- |
| The requested document cannot be uniquely identified. | Deny | Prevents execution. |
| The requested document is not authorized for disclosure. | Deny | Prevents execution. |
| The NDA approval process is pending. | Hold | Maintains the pending Transaction and prevents execution. |
| Substantive uncertainty exists regarding potentially confidential information. | Hold | Prevents execution pending resolution through Human Vigilance. |
| All applicable evaluations and authorization requirements are satisfied. | Allow | Permits execution if independent execution conditions are also satisfied. |
| All substantive evaluations are satisfied, but the AI Model is not authorized for the operation. | Allow | Independently prevents execution. |
| All substantive evaluations are satisfied, but an independent security mechanism reports a predefined security violation. | Allow | Independently prevents execution. |
| An authorized party issues a Stop instruction before transmission. | Allow | Prevents execution in accordance with the Stop instruction. |

The Execution Boundary does not independently evaluate the contents of the new product document or interpret the NDA.

Its role is to enforce the upstream disposition and independently established execution conditions.

---

## 11. Technical Enforcement Mechanisms

The Execution Boundary is an architectural function rather than a requirement for a single centralized technical component.

Depending on the execution environment, enforcement may be implemented through existing or dedicated mechanisms, including:

- API gateways.
- Application-level execution controls.
- Identity and access management systems.
- Operating system security mechanisms.
- Network security controls.
- Database and storage access controls.
- Endpoint security mechanisms.
- Independent operational systems.
- Hardware-supported enforcement mechanisms.

Technologies such as Linux Security Modules (LSM) and extended Berkeley Packet Filter (eBPF) may be explored as potential implementation mechanisms for applicable technical boundaries.

The selection of implementation mechanisms depends on the characteristics of the execution environment.

Effective enforcement requires that the relevant execution paths cannot bypass the applicable Execution Boundary.

---

## 12. Decision-State Evidence (DSE)

Execution control information must be recorded as part of Decision-State Evidence (DSE).

Illustrative information includes:

| Information Category | Description |
| --- | --- |
| Transaction Identifier | Identifier of the relevant Transaction. |
| Decision | Upstream Decision and its associated reference information. |
| Configuration Version | Version of the applicable execution control configuration. |
| Execution Conditions | Applicable conditions and their verification results. |
| External Verification | References to required independent verification results. |
| Waiting Period | Applicable waiting requirements and their completion status. |
| Execution Authority | Relevant authority information and verification results. |
| Final Human Approval | Approval identity, scope, time, and associated reference information. |
| Intervention | Stop instruction, issuing authority, scope, reason, and time. |
| Execution Disposition | Actual execution control disposition. |
| Execution Status | Status of the execution process. |
| Outcome | Actual execution outcome, where available. |

The upstream Decision and the actual execution disposition must remain distinguishable.

For example, an upstream Allow Decision may coexist with an actual execution disposition of Hold, Deny, or Stop.

Such differences must remain traceable rather than being concealed through modification of the original Decision.

---

## 13. Design Strengths and Limitations

The Execution Boundary deliberately prioritizes enforcement reliability over functional diversity.

AI-based evaluation and deterministic execution control possess different characteristics.

| Characteristic | AI-Based Evaluation | Execution Boundary |
| --- | --- | --- |
| Adaptability to diverse circumstances | Potentially high | Limited to predefined conditions |
| Contextual interpretation | Supported | Not performed |
| Identification of previously unrecognized risks | Potentially supported | Limited to established detection and enforcement conditions |
| Evaluation of complex information | Supported | Not performed |
| Reproducibility | Not necessarily guaranteed | Deterministic under identical relevant conditions and inputs |
| Enforcement of predefined execution restrictions | Cannot be guaranteed by AI reasoning alone | Primary architectural function |

The Execution Boundary cannot independently identify every inappropriate action or compensate for every deficiency in Policy design.

It cannot provide the same functional diversity or contextual adaptability as AI-based evaluation.

This limitation is inherent in its design.

However, the deliberate restriction of its functions enables a higher degree of enforcement reliability.

Even when Policy evaluation design is deficient, Machine Vigilance fails to identify a risk, and Human Vigilance also fails to identify the same risk, an independently established execution boundary may still prevent the resulting action.

This does not guarantee the prevention of all adverse outcomes.

The effectiveness of the Execution Boundary depends on the adequacy of its predefined conditions, the reliability of the underlying enforcement mechanisms, and the coverage of relevant execution paths.

I2EA therefore does not attempt to achieve safety through AI-based evaluation or deterministic execution control alone.

Instead, it combines their complementary characteristics within a multilayered governance architecture.

---

## 14. Relationship to Quality Assurance and Residual Risk

The Execution Boundary is not intended to compensate for AI systems that fail to satisfy the quality requirements necessary for their intended use.

AI systems must undergo appropriate quality evaluation and authorization before operational deployment.

The respective responsibilities can be distinguished as follows:

| Governance Layer | Primary Responsibility |
| --- | --- |
| Model Lifecycle | Establishing and maintaining the quality and suitability of AI systems. |
| Machine Vigilance | Performing operational evaluation and monitoring. |
| Human Vigilance | Addressing substantive evaluation uncertainty and supporting governance improvement. |
| Execution Boundary | Enforcing predefined execution conditions independently of AI-based reasoning. |
| Residual Risk Management | Addressing risks remaining after applicable quality assurance and operational controls. |

Residual risks may be addressed through organizational risk acceptance, financial provisions, insurance, or other appropriate mechanisms.

Insurance is not a substitute for quality assurance or operational governance.

The appropriate combination of quality requirements, operational controls, execution restrictions, and residual risk management must reflect the characteristics and potential consequences of the intended AI use.

---

## 15. Scope and Separation of Responsibilities

The following functions are outside the responsibility of the Execution Boundary.

| Function | Responsible Component or Domain |
| --- | --- |
| AI Model quality evaluation | Model Lifecycle |
| Policy interpretation and machine-readable translation | Translation Hub |
| Identification of applicable Policies | Policy Binding |
| Substantive operational evaluation | Machine Vigilance |
| Resolution of substantive evaluation uncertainty | Human Vigilance |
| Investigation of individual intent or misconduct | Existing organizational governance mechanisms |
| Disciplinary or legal action | Existing organizational and legal mechanisms |
| Financial compensation | Insurance and other residual risk management mechanisms |
| Recovery of completed transactions | Existing operational and recovery mechanisms |

The Execution Boundary may exchange information with these components and mechanisms where necessary.

However, such information exchange does not transfer their substantive responsibilities to the Execution Boundary.

---

## 16. Related Components

- [01. Translation Hub](../01-translation-hub/)
- [02. Policy Binding](../02-policy-binding/)
- [03. Machine Vigilance](../03-machine-vigilance/)
- [05. Data Model](../05-data-model/)
- [06. AIDOA](../06-reporting-aidoa/)
- [99. Integrated Demo](../99-integrated-demo/)

---

## Development Status

This component is under development as part of the I2EA Reference Implementation.

The initial implementation will explore selected deterministic execution controls, independent execution conditions, Transaction-level intervention, and their integration with Decision-State Evidence (DSE).

The illustrative conditions and scenarios presented in this document do not constitute an exhaustive execution control specification or a production-ready implementation.

Further technical development will address implementation mechanisms, interface specifications, configuration structures, intervention authority, and execution path coverage.

---

## Reference Implementation: Execution Pipeline

The Project Sakura reference implementation demonstrates
the deterministic enforcement of execution conditions,
from the initial Execution Boundary check through
simulated execution and the generation of Execution
and Outcome evidence.

### Implementation Components

| Component | Responsibility |
| --- | --- |
| `execution_boundary.py` | Initial enforcement of upstream Decisions and independent execution conditions. |
| `validate_configuration.py` | Validation of the Execution Boundary configuration. |
| `verify_execution_context.py` | Verification of consistency between evaluated and actual execution contexts. |
| `load_technical_authorization.py` | Retrieval of technical authorization information. |
| `technical_boundary.py` | Enforcement of authorized device and AI model conditions. |
| `additional_conditions.py` | Handling of additional execution requirements. |
| `direct_intervention.py` | Verification and enforcement of applicable Stop instructions. |
| `pre_execution_check.py` | Reverification of execution conditions immediately before execution. |
| `runtime_execution_control.py` | Monitoring, interruption, and safe-state confirmation during simulated execution. |
| `execution_lifecycle.py` | Coordination of the simulated execution lifecycle. |
| `simulated_execution.py` | Simulation of execution, completion, and interruption. |
| `execution_evidence.py` | Generation of transaction-linked Execution and Outcome records. |
| `execution_pipeline.py` | Integration of the execution control and evidence generation components. |

### Execution Control Flow

```mermaid
flowchart TD
    A[Evaluation / Decision / Authority]
    B[Initial Execution Boundary Check]
    C{Execution permitted?}
    D[Pre-Execution Check]
    E{Execution conditions satisfied?}
    F[Simulated Execution]
    G[Runtime Execution Control]
    H{Runtime disposition}
    I[Continue Execution]
    J[Stop Execution]
    K[Safe-State Verification]
    L[Execution Evidence]
    M[Outcome Evidence]
    N[Decision-State Evidence]

    A --> B --> C
    C -->|ALLOW| D
    C -->|HOLD or DENY| L
    D --> E
    E -->|ALLOW| F
    E -->|HOLD or DENY| L
    F --> G --> H
    H -->|CONTINUE| I
    I -->|Additional steps| G
    I -->|Completed| L
    H -->|STOP| J --> K --> L
    L --> M
    M -.->|Subsequent integration| N
```

This flow illustrates the principal execution control
paths. Additional failure-handling paths are implemented
within the individual components.

### Pre-Execution Verification

An initial ALLOW disposition does not constitute
unconditional permission to execute.

Immediately before execution, the reference implementation
retrieves the current execution context and intervention
information and performs another Execution Boundary check.

Changes to execution conditions, including document
identity, document content hash, recipient information,
device authorization, and applicable Stop instructions,
may prevent execution.

An initial HOLD or DENY disposition is preserved.

The reference implementation does not independently
resolve upstream evaluation uncertainty or modify
the upstream Decision.

### Runtime Execution Control

During simulated execution, intervention information
is checked before each execution step.

When an applicable Stop instruction is identified,
or when required intervention information cannot be
verified, the execution component is instructed to stop.

The implementation distinguishes between:

- A Stop instruction being issued.
- Execution stopping being confirmed.
- A safe state being confirmed.
- Further human intervention being required.

These conditions are recorded separately.

A Stop instruction alone does not constitute evidence
that execution has successfully stopped or that a safe
state has been established.

### Execution Dispositions and States

Execution dispositions and execution states represent
different aspects of execution control.

| Execution Disposition | Meaning |
| --- | --- |
| ALLOW | Execution is permitted within the applicable conditions. |
| HOLD | Execution is withheld pending resolution of uncertainty or unmet requirements. |
| DENY | Execution is prohibited. |
| STOP | Ongoing or potentially initiated execution is subject to interruption. |

| Execution State | Meaning |
| --- | --- |
| NOT_STARTED | Execution has not been initiated. |
| START_UNCONFIRMED | Successful initiation of execution has not been confirmed. |
| IN_PROGRESS | Execution is ongoing. |
| COMPLETED | Simulated execution has completed. |
| STOP_UNCONFIRMED | Successful interruption has not been confirmed. |
| STOPPED | Interruption has been confirmed, but a safe state has not been confirmed. |
| SAFE_STATE | A safe state has been confirmed within the simulated environment. |

CONTINUE is an intermediate runtime control disposition,
rather than a final execution disposition.

### Execution and Outcome Evidence

Execution and Outcome are generated as separate,
transaction-linked evidence records.

The Execution record preserves:

- Transaction ID and parent Transaction ID, where available.
- Decision ID.
- Authority Record ID.
- Upstream Decision.
- Execution disposition and execution state.
- Execution initiation and completion timestamps.
- Pre-execution verification results.
- Runtime monitoring and intervention results.
- Simulated execution step results.
- Execution errors.
- Human intervention requirements.

The Outcome record preserves:

- Transaction ID.
- Execution ID.
- Decision ID and Authority Record ID.
- Execution disposition and execution state.
- Recorded execution outcome.
- Human intervention requirements.
- Simulation and operational authorization indicators.

The upstream Decision is preserved independently of
the final execution disposition.

For example, an upstream ALLOW Decision may coexist
with a subsequent DENY or STOP disposition.

Under the normal pipeline path, evidence is generated
for completed, withheld, prohibited, and interrupted
execution requests.

The absence of actual execution does not remove a
request from the intended evidence coverage.

### Integration with Decision-State Evidence

The Execution and Outcome records provide inputs
for subsequent integration with Decision-State Evidence
(DSE).

Transaction identifiers and explicit record references
are used to maintain relationships between Decision,
Authority, Execution, and Outcome.

The current implementation generates these records
in memory.

Persistent storage, comprehensive evidence coverage,
duplicate prevention, and tamper-evident recording
are addressed as subsequent implementation requirements.

### Testing

The reference implementation includes unit tests
and integrated scenario tests.

The test suite covers:

- Execution Boundary configuration validation.
- Enforcement of upstream Decisions.
- Technical authorization conditions.
- Execution context consistency.
- Direct intervention.
- Pre-execution verification.
- Runtime execution control.
- Execution lifecycle management.
- Execution and Outcome evidence generation.
- Integration with Policy Binding and Machine Vigilance.

From the `reference-implementation` directory,
the Execution Boundary test suite can be invoked using:

```bash
python -m unittest discover -s 04-execution-boundary/tests -v
```

The Machine Vigilance test suite can be invoked using:

```bash
python -m unittest discover -s 03-machine-vigilance/tests -v
```

The integrated tests use simulated AI evaluation
responses and do not require a commercial AI API.

### Implementation Scope and Limitations

This implementation is a research-oriented reference
implementation for Project Sakura.

It demonstrates the architectural separation of
substantive evaluation, Decision, Authority,
execution control, and evidence generation.

The following limitations apply:

- All execution is simulated.
- No actual external document transmission is performed.
- No operational execution authorization is granted.
- Intervention authority is represented using scenario data.
- Safe-state verification is limited to the simulated
  execution component.
- Runtime monitoring is performed at execution step
  boundaries rather than through continuous asynchronous
  enforcement.
- Atomic verification and execution are not implemented.
- Real-time timeout enforcement is not implemented.
- Mandatory waiting periods, external verification,
  and final human approval are represented as configurable
  requirements, but their complete enforcement mechanisms
  are not implemented.
- Persistent and tamper-evident evidence storage is
  not implemented.
- Comprehensive exception-path evidence preservation
  and duplicate execution prevention remain subsequent
  implementation requirements.

The reference implementation must not be interpreted
as a production-ready execution enforcement system
or as evidence of operational safety certification.
