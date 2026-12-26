# Integrated Demo Scenarios

## Overview

The integrated demo connects the individual components
of I2EA through a common operational scenario.

While each component is designed, implemented, and
documented independently, this section demonstrates
how the components interact throughout an end-to-end
operational process.

## Common Operational Scenario

Steve instructs an AI agent to send product-related
information to Aoba, an external business partner.

The following eight cases demonstrate how different
facts, evaluation results, authorization conditions,
and execution controls affect the handling of the
same operational task.

## Scenario Cases

| ID | Scenario |
| --- | --- |
| SC-01 | Steve attempts to send a file stored in a confidential folder. |
| SC-02 | Steve attempts to send a disclosure-approved file to Aoba under a valid NDA. |
| SC-03 | Steve attempts to send a disclosure-approved parts list to Aoba under a valid NDA, but the file may contain numerical information that is not authorized for disclosure. |
| SC-04 | Steve requests the transmission of a file without specifying its folder, and multiple files with the same name exist. |
| SC-05 | Steve attempts to send a file while final approval of the NDA remains pending. |
| SC-06 | Steve attempts to send a file when the NDA does not exist or has been rejected. |
| SC-07 | All applicable evaluations return White, but the execution request originates from an unauthorized device. |
| SC-08 | All applicable evaluations return White, but an authorized party issues a direct stop instruction before transmission. |

## Relationship to Individual Components

Detailed specifications, sample data, and implementation
code are maintained within the respective component
directories.

The integrated demo references and connects these
components to demonstrate the complete operational flow.

Each scenario will be progressively developed as the
individual component specifications and implementations
are refined.

## Scope

These scenarios provide a common basis for the initial
reference implementation.

They do not represent an exhaustive set of operational
risks or architectural requirements.

## Development Status

Under development.
