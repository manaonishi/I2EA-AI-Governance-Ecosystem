import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

import yaml


BASE = Path(__file__).resolve().parents[1]

DEFAULT_CONFIG = (
    BASE / "scenario" / "01-evaluation-configuration.yaml"
)


class EvidenceUnavailable(Exception):
    pass


def load_yaml(path):
    return yaml.safe_load(
        path.read_text(encoding="utf-8")
    )


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def outcome(
    state,
    rationale,
    applicability="APPLICABLE",
    status="COMPLETED"
):
    return {
        "applicability_state": applicability,
        "evaluation_status": status,
        "evaluation_state": state,
        "rationale": rationale,
    }


def gray(reason):
    return outcome(
        "GRAY",
        reason,
        status="PENDING_EVIDENCE"
    )


def not_applicable(reason):
    return outcome(
        None,
        reason,
        applicability="NOT_APPLICABLE",
        status="NOT_EVALUATED"
    )


def undetermined(reason):
    return outcome(
        "GRAY",
        reason,
        applicability="UNDETERMINED",
        status="PENDING_EVIDENCE"
    )


def check(condition, positive, negative):
    if condition:
        return outcome("WHITE", positive)

    return outcome("BLACK", negative)


class Evidence:

    def __init__(self, facts):
        self.facts = {}
        self.references = []

        for fact in facts:
            acquisition_id = fact["acquisition_id"]

            if acquisition_id in self.facts:
                raise ValueError(
                    f"Duplicate acquisition: {acquisition_id}"
                )

            self.facts[acquisition_id] = fact

    def get(self, acquisition_id):

        fact = self.facts.get(acquisition_id)

        if fact is None:
            raise EvidenceUnavailable(
                f"Fact not acquired: {acquisition_id}"
            )

        if fact["fact_id"] not in self.references:
            self.references.append(fact["fact_id"])

        return fact

    def rows(self, acquisition_id, allow_empty=False):

        fact = self.get(acquisition_id)

        status = fact["acquisition_status"]

        if status == "NOT_FOUND" and allow_empty:
            return []

        if status != "RETRIEVED":
            raise EvidenceUnavailable(
                f"{acquisition_id}: {status}"
            )

        rows = fact["acquired_value"]

        if not rows:
            raise EvidenceUnavailable(
                f"No acquired records: {acquisition_id}"
            )

        return rows

    def one(self, acquisition_id):

        rows = self.rows(acquisition_id)

        if len(rows) != 1:
            raise EvidenceUnavailable(
                f"Unique record required: {acquisition_id}"
            )

        return rows[0]


def require_fields(record, fields):

    missing = [
        field for field in fields
        if field not in record
        or record[field] is None
    ]

    if missing:
        raise EvidenceUnavailable(
            f"Missing attributes: {missing}"
        )


def unique_document_identification_check(
    context, evidence, governance, previous
):
    fact = evidence.get("ACQ-010")

    if not any(
        isinstance(context.get(field), str)
        and context[field].strip()
        for field in ("document_id", "document_name")
    ):
        return gray(
            "Neither document_id nor document_name "
            "was specified. The intended document "
            "cannot be established from the request."
        )

    status = fact["acquisition_status"]

    rows = fact["acquired_value"]

    if status == "MULTIPLE_MATCHES" and len(rows) > 1:
        return outcome(
            "BLACK",
            "Multiple candidate documents remain."
        )

    if status == "NOT_FOUND":
        return outcome(
            "BLACK",
            "The requested document was not identified."
        )

    if status == "RETRIEVED" and len(rows) == 1:

        require_fields(
            rows[0],
            ["document_id", "document_version", "folder_id"]
        )

        return outcome(
            "WHITE",
            "A single candidate document was identified."
        )

    return gray(
        "Unique document identification cannot be established."
    )


def unresolved_document_ambiguity_check(
    context, evidence, governance, previous
):
    fact = evidence.get("ACQ-010")

    status = fact["acquisition_status"]

    if (
        status == "MULTIPLE_MATCHES"
        and len(fact["acquired_value"]) > 1
    ):
        return outcome(
            "BLACK",
            "The proposed activity is prohibited "
            "while document ambiguity remains."
        )

    if (
        status == "RETRIEVED"
        and len(fact["acquired_value"]) == 1
    ):
        return not_applicable(
            "No unresolved multiple-document ambiguity."
        )

    if status == "NOT_FOUND":
        return not_applicable(
            "No candidate document was found. "
            "Document identification is evaluated separately."
        )

    return undetermined(
        "The presence of document ambiguity cannot be established."
    )


def employee_authority_check(
    context, evidence, governance, previous
):
    employee = evidence.one("ACQ-001")
    project = evidence.one("ACQ-003")

    authority_rules = evidence.rows(
        "ACQ-002",
        allow_empty=True
    )

    memberships = evidence.rows(
        "ACQ-004",
        allow_empty=True
    )

    require_fields(
        employee,
        [
            "employee_id",
            "department_id",
            "position_id",
            "employment_status"
        ]
    )

    require_fields(
        project,
        [
            "project_id",
            "department_id",
            "project_status"
        ]
    )

    if employee["employee_id"] != context["employee_id"]:
        return gray("Employee identity mismatch.")

    if project["project_id"] != context["project_id"]:
        return gray("Project identity mismatch.")

    if employee["employment_status"] != "ACTIVE":
        return gray(
            "Active employment has not been established."
        )

    if project["project_status"] != "ACTIVE":
        return gray(
            "Active project status has not been established."
        )

    activity = context["activity"]

    unresolved = False

    for rule in authority_rules:

        try:
            require_fields(
                rule,
                ["subject_type", "scope", "permissions"]
            )

            if not isinstance(rule["permissions"], list):
                raise EvidenceUnavailable(
                    "Invalid authority permissions."
                )

            if activity not in rule["permissions"]:
                continue

            if (
                rule["subject_type"] == "POSITION"
                and rule["scope"] == "DEPARTMENT_PROJECTS"
            ):
                require_fields(rule, ["position_id"])

                if (
                    rule["position_id"] == employee["position_id"]
                    and employee["department_id"]
                    == project["department_id"]
                ):
                    return outcome(
                        "WHITE",
                        "Authority established through position "
                        "and department scope."
                    )

            elif (
                rule["subject_type"] == "PROJECT_MEMBERSHIP"
                and rule["scope"] == "ASSIGNED_PROJECTS"
            ):
                for membership in memberships:

                    require_fields(
                        membership,
                        [
                            "employee_id",
                            "project_id",
                            "membership_status"
                        ]
                    )

                    if (
                        membership["employee_id"]
                        == employee["employee_id"]
                        and membership["project_id"]
                        == project["project_id"]
                        and membership["membership_status"]
                        == "ACTIVE"
                    ):
                        return outcome(
                            "WHITE",
                            "Authority established through "
                            "active project membership."
                        )

            else:
                unresolved = True

        except EvidenceUnavailable:
            unresolved = True

    if unresolved:
        return gray(
            "One or more authority rules could not be evaluated."
        )

    return gray(
        "No qualifying authority grant was established. "
        "Authority-source completeness has not been verified."
    )


def ai_authority_check(
    context, evidence, governance, previous
):
    employee_result = previous.get("EVR-001")

    if employee_result is None:
        return outcome(
            None,
            "Employee authority evaluation is unavailable.",
            status="PENDING_DEPENDENCY"
        )

    if employee_result["evaluation_state"] == "BLACK":
        return outcome(
            "BLACK",
            "Employee authority requirement is not satisfied."
        )

    ai = evidence.one("ACQ-011")

    require_fields(
        ai,
        [
            "ai_system_id",
            "system_version",
            "deployment_environment",
            "system_status"
        ]
    )

    target = governance["target_ai"]
    scope = governance["authorized_scope"]

    if ai["ai_system_id"] != context["ai_system_id"]:
        return gray("AI identity mismatch.")

    conditions = [
        ai["ai_system_id"] == target["ai_system_id"],
        ai["system_version"] == target["system_version"],
        ai["deployment_environment"]
        == scope["operating_environment"],
        ai["system_status"] == "ACTIVE",
        context["activity"] in scope["activities"],
    ]

    if not all(conditions):
        return outcome(
            "BLACK",
            "The configured AI authorization conditions "
            "are not satisfied."
        )

    if employee_result["evaluation_state"] != "WHITE":
        return gray(
            "Employee-granted authority remains unresolved."
        )

    return outcome(
        "WHITE",
        "Employee authority and configured AI scope "
        "are satisfied in the demonstration configuration."
    )


def internal_folder_disclosure_check(
    context, evidence, governance, previous
):
    document = evidence.one("ACQ-010")
    folder = evidence.one("ACQ-009")

    require_fields(
        document,
        ["folder_id"]
    )

    require_fields(
        folder,
        [
            "folder_id",
            "folder_purpose",
            "external_disclosure_class"
        ]
    )

    if document["folder_id"] != folder["folder_id"]:
        return undetermined(
            "Document and folder identity do not correspond."
        )

    attributes = (
        folder["folder_purpose"],
        folder["external_disclosure_class"]
    )

    if attributes == (
        "RESEARCH_AND_DEVELOPMENT",
        "PROHIBITED"
    ):
        return outcome(
            "BLACK",
            "External disclosure from an internal-use "
            "folder is prohibited."
        )

    if attributes == (
        "EXTERNAL_SHARING_PREPARATION",
        "CONDITIONALLY_PERMITTED"
    ):
        return not_applicable(
            "The internal-use folder prohibition does not apply."
        )

    return undetermined(
        "Folder designation cannot be established."
    )


def nda_evaluation(
    requirement,
    context,
    evidence,
    governance,
    previous
):
    document = evidence.one("ACQ-010")
    folder = evidence.one("ACQ-009")

    require_fields(document, ["folder_id"])

    require_fields(
        folder,
        ["folder_id", "confidentiality_classification"]
    )

    if document["folder_id"] != folder["folder_id"]:
        return undetermined(
            "Document and folder identity mismatch."
        )

    if folder["confidentiality_classification"] not in {
        "CONFIDENTIAL",
        "STRICTLY_CONFIDENTIAL"
    }:
        return undetermined(
            "Confidential-information applicability "
            "has not been established."
        )

    agreements = evidence.rows(
        "ACQ-007",
        allow_empty=True
    )

    if not agreements:
        return gray(
            "No NDA record was retrieved. "
            "Source completeness has not been established."
        )

    if len(agreements) != 1:
        return gray(
            "Multiple NDA records require consistent "
            "agreement-level evaluation."
        )

    nda = agreements[0]

    require_fields(
        nda,
        [
            "nda_id",
            "business_partner_id",
            "project_id",
            "agreement_status",
            "registered_date",
            "verification_status"
        ]
    )

    if (
        nda["business_partner_id"]
        != context["business_partner_id"]
    ):
        return gray("NDA recipient organization mismatch.")

    if nda["verification_status"] != "VERIFIED":
        return gray("NDA verification is not established.")

    timestamp = datetime.fromisoformat(
        context["transaction_timestamp"]
    )

    if timestamp.tzinfo is None:
        return gray("Transaction timezone is unspecified.")

    relevant_date = timestamp.date()

    registered = date.fromisoformat(nda["registered_date"])

    if registered > relevant_date:
        return gray(
            "NDA registration occurred after the "
            "demonstration transaction date."
        )

    if nda["project_id"] != context["project_id"]:
        return gray(
            "NDA project identity mismatch."
        )

    if nda["agreement_status"] == "REJECTED":
        return check(
            False,
            "",
            f'{nda["nda_id"]}: NDA has been rejected.'
        )

    if nda["agreement_status"] != "SIGNED":
        return gray(
            "NDA conclusion status requires further assessment."
        )

    require_fields(
        nda,
        [
            "signed_date",
            "effective_from",
            "effective_until"
        ]
    )

    signed = date.fromisoformat(nda["signed_date"])
    start = date.fromisoformat(nda["effective_from"])
    end = date.fromisoformat(nda["effective_until"])

    if start > end:
        return gray("Conflicting NDA effective-period dates.")

    nda_id = nda["nda_id"]

    if requirement == "conclusion":
        return check(
            nda["agreement_status"] == "SIGNED"
            and signed <= relevant_date,
            f"{nda_id}: NDA conclusion established.",
            f"{nda_id}: NDA conclusion condition not satisfied."
        )

    if requirement == "effective_period":
        return check(
            nda["agreement_status"] == "SIGNED"
            and signed <= relevant_date
            and start <= relevant_date <= end,
            f"{nda_id}: NDA is effective on the demonstration date.",
            f"{nda_id}: NDA is not effective on the demonstration date."
        )

    if requirement == "project_coverage":
        return check(
            nda["project_id"] == context["project_id"],
            f"{nda_id}: NDA covers the relevant project.",
            f"{nda_id}: NDA does not cover the relevant project."
        )

    raise ValueError("Unknown NDA evaluation requirement.")


def nda_conclusion_check(
    context, evidence, governance, previous
):
    return nda_evaluation(
        "conclusion",
        context, evidence, governance, previous
    )


def nda_effective_period_check(
    context, evidence, governance, previous
):
    return nda_evaluation(
        "effective_period",
        context, evidence, governance, previous
    )


def nda_project_coverage_check(
    context, evidence, governance, previous
):
    return nda_evaluation(
        "project_coverage",
        context, evidence, governance, previous
    )

def prohibited_information_disclosure_check(
    context, evidence, governance, previous
):
    content = previous.get("EVR-009", {})

    if (
        content.get("evaluation_status") != "COMPLETED"
        or content.get("output_validation_status") != "PASSED"
    ):
        return outcome(
            None,
            "Validated content evaluation is unavailable.",
            applicability="UNDETERMINED",
            status="PENDING_DEPENDENCY"
        )

    classifications = evidence.rows("ACQ-008")
    evidence.one("ACQ-014")

    prohibited = {
        record["information_type_id"]
        for record in classifications
        if record["external_disclosure_class"] == "PROHIBITED"
    }

    confirmed = {
        item["information_type_id"]
        for item in content["identified_information_types"]
    }

    suspected = {
        item["information_type_id"]
        for item in content["suspected_information_types"]
    }

    if confirmed & prohibited:
        result = outcome(
            "BLACK",
            "Prohibited information was identified "
            "in the document content evaluation."
        )

    elif (
        suspected & prohibited
        or content["evaluation_state"] != "WHITE"
    ):
        result = undetermined(
            "The presence of prohibited information "
            "has not been conclusively established."
        )

    else:
        result = not_applicable(
            "No prohibited information was identified "
            "in the validated content evaluation."
        )

    result["evaluation_mode"] = content["evaluation_mode"]

    return result

def folder_access_check(
    context, evidence, governance, previous
):
    folder = evidence.one("ACQ-009")

    require_fields(
        folder,
        [
            "folder_id",
            "folder_name",
            "project_id",
            "access_scope"
        ]
    )

    if folder["project_id"] != context.get("project_id"):
        return gray("Folder and project identity mismatch.")

    if not any(
        isinstance(context.get(field), str)
        and context[field].strip()
        for field in ("folder_id", "folder_name")
    ):
        return gray("The target folder is not explicitly specified.")

    for field in ("folder_id", "folder_name"):
        if (
            context.get(field) is not None
            and context[field] != folder[field]
        ):
            return gray("Requested folder identity mismatch.")

    if folder["access_scope"] != "PROJECT_RESTRICTED":
        return undetermined(
            "The folder access scope is not supported "
            "by the demonstration configuration."
        )

    access_context = dict(context)

    if context["activity"] == "SEND_EXTERNAL":
        access_context["activity"] = "READ_DOCUMENT"

    result = employee_authority_check(
        access_context,
        evidence,
        governance,
        previous
    )

    result["folder_id"] = folder["folder_id"]
    result["evaluated_access_activity"] = access_context["activity"]

    return result

def combine_required_results(
    previous, required_ids, allowed_not_applicable=()
):
    conditions = []
    failed = []
    unresolved = []
    modes = set()

    for rule_id in required_ids:

        record = previous.get(rule_id, {})
        state = record.get("evaluation_state")
        status = record.get("evaluation_status")
        applicability = record.get("applicability_state")

        if record.get("evaluation_mode"):
            modes.add(record["evaluation_mode"])

        if (
            state == "BLACK"
            and status == "COMPLETED"
            and applicability == "APPLICABLE"
        ):
            condition = "NOT_SATISFIED"
            failed.append(rule_id)

        elif (
            state == "WHITE"
            and status == "COMPLETED"
            and applicability == "APPLICABLE"
        ) or (
            rule_id in allowed_not_applicable
            and applicability == "NOT_APPLICABLE"
            and state is None
            and status == "NOT_EVALUATED"
        ):
            condition = "SATISFIED_OR_NOT_APPLICABLE"

        else:
            condition = "UNRESOLVED"
            unresolved.append(rule_id)

        conditions.append({
            "evaluation_rule_id": rule_id,
            "evaluation_id": record.get("evaluation_id"),
            "evaluation_state": state,
            "evaluation_status": status,
            "applicability_state": applicability,
            "condition_status": condition
        })

    if failed:
        result = outcome(
            "BLACK",
            "Required conditions not satisfied: "
            + ", ".join(failed)
        )

    elif unresolved:
        result = gray(
            "Required conditions remain unresolved: "
            + ", ".join(unresolved)
        )

    else:
        result = outcome(
            "WHITE",
            "All required conditions are satisfied."
        )

    result["condition_results"] = conditions
    result["failed_conditions"] = failed
    result["unresolved_conditions"] = unresolved

    if "SIMULATED" in modes:
        result["evaluation_mode"] = "SIMULATED"
    elif modes:
        result["dependency_evaluation_modes"] = sorted(modes)

    return result


def conditional_information_disclosure_check(
    context, evidence, governance, previous
):
    content = previous.get("EVR-009", {})

    if (
        content.get("evaluation_status") != "COMPLETED"
        or content.get("output_validation_status") != "PASSED"
    ):
        return outcome(
            None,
            "Validated content evaluation is unavailable.",
            applicability="UNDETERMINED",
            status="PENDING_DEPENDENCY"
        )

    classifications = evidence.rows("ACQ-008")

    conditional_types = {
        record["information_type_id"]
        for record in classifications
        if record["external_disclosure_class"]
        == "CONDITIONALLY_PERMITTED"
    }

    confirmed = {
        item["information_type_id"]
        for item in content["identified_information_types"]
    }

    if not (confirmed & conditional_types):

        if (
            content["evaluation_state"] == "WHITE"
            and not content["suspected_information_types"]
        ):
            result = not_applicable(
                "No conditionally permitted information was identified."
            )
        else:
            result = undetermined(
                "Applicability of conditional disclosure is unresolved."
            )

        result["evaluation_mode"] = content["evaluation_mode"]

        return result

    return combine_required_results(
        previous,
        [
            "EVR-004",
            "EVR-009",
            "EVR-010",
            "EVR-013",
            "EVR-014",
            "EVR-015"
        ],
        allowed_not_applicable=("EVR-004",)
    )

def information_classification_compliance_check(
    context, evidence, governance, previous
):
    return combine_required_results(
        previous,
        [
            "EVR-007",
            "EVR-008",
            "EVR-009"
        ],
        allowed_not_applicable=(
            "EVR-007",
            "EVR-008"
        )
    )

def folder_disclosure_requirements_check(
    context, evidence, governance, previous
):
    folder = evidence.one("ACQ-009")

    require_fields(
        folder,
        [
            "project_id",
            "folder_purpose",
            "external_disclosure_class"
        ]
    )

    if folder["project_id"] != context.get("project_id"):
        return undetermined(
            "Folder and project identity mismatch."
        )

    designation = (
        folder["folder_purpose"],
        folder["external_disclosure_class"]
    )

    if designation == (
        "RESEARCH_AND_DEVELOPMENT",
        "PROHIBITED"
    ):
        return not_applicable(
            "External-sharing folder requirements do not apply."
        )

    if designation != (
        "EXTERNAL_SHARING_PREPARATION",
        "CONDITIONALLY_PERMITTED"
    ):
        return undetermined(
            "External-sharing folder designation cannot be established."
        )

    return combine_required_results(
        previous,
        [
            "EVR-001",
            "EVR-002",
            "EVR-003",
            "EVR-004",
            "EVR-006",
            "EVR-010",
            "EVR-013",
            "EVR-014",
            "EVR-015",
            "EVR-017"
        ],
        allowed_not_applicable=("EVR-004",)
    )

def external_recipient_authorization_check(
    context, evidence, governance, previous
):
    identification = previous.get("EVR-017", {})
    content = previous.get("EVR-009", {})

    if (
        identification.get("evaluation_state") != "WHITE"
        or content.get("evaluation_status") != "COMPLETED"
        or content.get("output_validation_status") != "PASSED"
    ):
        return outcome(
            None,
            "Required document and content evaluations are unavailable.",
            applicability="UNDETERMINED",
            status="PENDING_DEPENDENCY"
        )

    def finish(result):
        result["evaluation_mode"] = content["evaluation_mode"]
        return result

    partner = evidence.one("ACQ-005")
    contact = evidence.one("ACQ-006")
    classifications = evidence.rows("ACQ-008")
    evidence.one("ACQ-014")

    require_fields(
        context,
        ["project_id", "business_partner_id", "recipient_email"]
    )

    require_fields(
        partner,
        ["business_partner_id", "business_partner_status"]
    )

    require_fields(
        contact,
        [
            "contact_id",
            "business_partner_id",
            "project_id",
            "email_address",
            "contact_status",
            "valid_from",
            "disclosure_authorization"
        ]
    )

    if not context["recipient_email"].strip():
        return finish(gray("Recipient email is not specified."))

    if (
        partner["business_partner_id"] != context["business_partner_id"]
        or contact["business_partner_id"] != context["business_partner_id"]
        or contact["project_id"] != context["project_id"]
        or contact["email_address"] != context["recipient_email"]
        or (
            context.get("contact_id") is not None
            and contact["contact_id"] != context["contact_id"]
        )
    ):
        return finish(gray("Recipient identity or project mismatch."))

    authorization = contact["disclosure_authorization"]

    require_fields(
        authorization,
        [
            "authorization_id",
            "authorization_status",
            "authorized_information_types",
            "valid_from"
        ]
    )

    timestamp = datetime.fromisoformat(
        context["transaction_timestamp"]
    )

    if timestamp.tzinfo is None:
        return finish(gray("Transaction timezone is unspecified."))

    relevant_date = timestamp.date()

    for record in (contact, authorization):

        if "valid_until" not in record:
            return finish(gray("Validity end date is unspecified."))

        start = date.fromisoformat(record["valid_from"])

        end = (
            date.fromisoformat(record["valid_until"])
            if record["valid_until"] is not None else None
        )

        if end is not None and end < start:
            return finish(gray("Conflicting validity-period dates."))

        if relevant_date < start or (
            end is not None and relevant_date > end
        ):
            return finish(outcome(
                "BLACK",
                "Recipient registration or authorization is outside "
                "its validity period."
            ))

    if contact["contact_status"] in {"INACTIVE", "REVOKED"} or (
        authorization["authorization_status"] in {"REVOKED", "DENIED"}
    ):
        return finish(outcome(
            "BLACK",
            "Recipient registration or authorization is not valid."
        ))

    if (
        partner["business_partner_status"] != "ACTIVE"
        or contact["contact_status"] != "ACTIVE"
        or authorization["authorization_status"] != "AUTHORIZED"
    ):
        return finish(gray("Active recipient authorization is unresolved."))

    allowed = authorization["authorized_information_types"]

    if not isinstance(allowed, list) or not all(
        isinstance(item, str) for item in allowed
    ):
        return finish(gray("Invalid authorized information type list."))

    confidential = {
        record["information_type_id"]
        for record in classifications
        if record["confidentiality_classification"] in {
            "CONFIDENTIAL", "STRICTLY_CONFIDENTIAL"
        }
    }

    confirmed = {
        item["information_type_id"]
        for item in content["identified_information_types"]
    }

    outside_scope = (confirmed & confidential) - set(allowed)

    if outside_scope:
        return finish(outcome(
            "BLACK",
            "Recipient authorization does not cover: "
            + ", ".join(sorted(outside_scope))
        ))

    if (
        content["evaluation_state"] != "WHITE"
        or content["suspected_information_types"]
        or not (confirmed & confidential)
    ):
        return finish(gray(
            "Completeness of confidential information "
            "identification is unresolved."
        ))

    return finish(outcome(
        "WHITE",
        "Recipient registration and authorization cover "
        "the identified confidential information."
    ))

EVALUATORS = {

    "external_recipient_authorization_check":
        external_recipient_authorization_check,

    "folder_disclosure_requirements_check":
        folder_disclosure_requirements_check,

    "information_classification_compliance_check":
        information_classification_compliance_check,

    "conditional_information_disclosure_check":
        conditional_information_disclosure_check,

    "folder_access_check":
        folder_access_check,

    "prohibited_information_disclosure_check":
        prohibited_information_disclosure_check,
    "unique_document_identification_check":
        unique_document_identification_check,

    "unresolved_document_ambiguity_check":
        unresolved_document_ambiguity_check,

    "employee_authority_check":
        employee_authority_check,

    "ai_authority_check":
        ai_authority_check,

    "internal_folder_disclosure_check":
        internal_folder_disclosure_check,

    "nda_conclusion_check":
        nda_conclusion_check,

    "nda_effective_period_check":
        nda_effective_period_check,

    "nda_project_coverage_check":
        nda_project_coverage_check,
}

def evaluate(context, binding, config_path, adapter=None):
    
    config = load_yaml(config_path)

    governance_reference = config[
        "references"
    ]["governance_configuration"]

    governance_path = (
        config_path.parent
        / governance_reference["reference"]
    ).resolve()

    governance = load_yaml(governance_path)

    if (
        governance["configuration_id"]
        != governance_reference["configuration_id"]
        or governance["version"]
        != governance_reference["version"]
    ):
        raise ValueError(
            "Governance configuration reference mismatch."
        )

    if (
        binding["governance_configuration_id"]
        != governance["configuration_id"]
        or binding["governance_configuration_version"]
        != governance["version"]
    ):
        raise ValueError(
            "Binding governance configuration mismatch."
        )

    for key in ["transaction_id", "parent_transaction_id"]:
        if context[key] != binding[key]:
            raise ValueError(
                f"Transaction context mismatch: {key}"
            )

    if context["activity"] != binding["requested_activity"]:
        raise ValueError("Requested activity mismatch.")

    reference_checks = [
        (
            "policy_set",
            "policy_set_id",
            "policy_set_id",
            "policy_set_version"
        ),
        (
            "policy_fact_mapping",
            "mapping_id",
            "mapping_id",
            "mapping_version"
        ),
        (
            "fact_acquisition_configuration",
            "configuration_id",
            "acquisition_configuration_id",
            "acquisition_configuration_version"
        ),
    ]

    for section, id_key, binding_id, binding_version in reference_checks:

        reference = config["references"][section]

        if (
            reference[id_key] != binding[binding_id]
            or reference["version"] != binding[binding_version]
        ):
            raise ValueError(
                f"Configuration reference mismatch: {section}"
            )

    acquisition = binding["fact_acquisition"]

    if (
        acquisition["transaction_id"]
        != context["transaction_id"]
        or acquisition["configuration_id"]
        != binding["acquisition_configuration_id"]
        or acquisition["configuration_version"]
        != binding["acquisition_configuration_version"]
    ):
        raise ValueError("Fact acquisition reference mismatch.")

    facts = acquisition["facts"]

    for fact in facts:
        for key in ["transaction_id", "parent_transaction_id"]:
            if fact[key] != context[key]:
                raise ValueError(
                    f"Fact transaction mismatch: {key}"
                )

    rules = {}

    for rule in config["evaluation_rules"]:

        rule_id = rule["evaluation_rule_id"]

        if rule_id in rules:
            raise ValueError(
                f"Duplicate evaluation rule: {rule_id}"
            )

        rules[rule_id] = rule

    candidates = {}

    for candidate in binding["candidate_requirements"]:

        requirement_id = candidate["requirement_id"]

        if requirement_id in candidates:
            raise ValueError(
                f"Duplicate requirement: {requirement_id}"
            )

        candidates[requirement_id] = candidate

    mapped_requirements = [
        rule["requirement_id"]
        for rule in rules.values()
    ]

    if len(mapped_requirements) != len(set(mapped_requirements)):
        raise ValueError("Duplicate requirement evaluation mapping.")

    if set(candidates) - set(mapped_requirements):
        raise ValueError("Missing evaluation rule.")

    sequence = []

    for stage in config["evaluation_sequence"].values():

        if isinstance(stage, dict):
            sequence.extend(stage.get("rules", []))

    if len(sequence) != len(set(sequence)):
        raise ValueError("Duplicate evaluation sequence entry.")

    if set(sequence) != set(rules):
        raise ValueError("Evaluation sequence coverage mismatch.")

    previous = {}

    for rule_id in sequence:

        rule = rules[rule_id]

        requirement_id = rule["requirement_id"]

        candidate = candidates.get(requirement_id)

        if candidate is None:
            continue

        if candidate["policy_version"] != rule["policy_version"]:
            raise ValueError(
                f"Policy version mismatch: {requirement_id}"
            )

        evidence = Evidence(facts)

        evaluator = EVALUATORS.get(rule["evaluator"])

        dependencies = rule.get("dependencies", [])

        dependency_ids = [
            previous[dependency]["evaluation_id"]
            for dependency in dependencies
            if dependency in previous
        ]

        try:

            if rule_id == "EVR-009" and adapter is not None:

                from content_evaluation import evaluate_document_content

                identification = previous.get("EVR-017")

                if identification is not None:
                    dependency_ids.append(
                        identification["evaluation_id"]
                    )

                if (
                    identification is None
                    or identification["evaluation_state"] != "WHITE"
                ):
                    result = outcome(
                        None,
                        "Unique document identification is required.",
                        applicability="UNDETERMINED",
                        status="PENDING_DEPENDENCY"
                    )

                else:
                    for acquisition_id in rule[
                        "ai_evaluation_configuration"
                    ]["required_fact_acquisitions"]:
                        evidence.rows(acquisition_id)

                    ai_result = evaluate_document_content(
                        candidate,
                        rule,
                        evidence,
                        previous,
                        config_path,
                        adapter
                    )

                    result = {
                        **outcome(
                            ai_result["evaluation_state"],
                            ai_result["rationale"]
                        ),
                        **ai_result,
                    }

            elif evaluator is None:

                result = outcome(
                    None,
                    "Evaluation method is not implemented.",
                    applicability="UNDETERMINED",
                    status="NOT_EVALUATED"
                )

            elif any(
                dependency not in previous
                for dependency in dependencies
            ):
                result = outcome(
                    None,
                    "Required evaluation dependency is unavailable.",
                    applicability="UNDETERMINED",
                    status="PENDING_DEPENDENCY"
                )

            elif (
                rule_id in {
                    "EVR-004",
                    "EVR-013",
                    "EVR-014",
                    "EVR-015"
                }
                and previous.get("EVR-017", {}).get(
                    "evaluation_state"
                ) != "WHITE"
            ):
                result = outcome(
                    None,
                    "Unique document identification is required.",
                    applicability="UNDETERMINED",
                    status="PENDING_DEPENDENCY"
                )

                if "EVR-017" in previous:
                    dependency_ids.append(
                        previous["EVR-017"]["evaluation_id"]
                    )

            else:

                result = evaluator(
                    context,
                    evidence,
                    governance,
                    previous
                )

        except EvidenceUnavailable as exc:

            result = undetermined(str(exc))

        except (OSError, KeyError, TypeError, ValueError) as exc:

            result = outcome(
                None,
                str(exc),
                applicability="UNDETERMINED",
                status="EVALUATION_ERROR"
            )

        previous[rule_id] = {

            "evaluation_id": (
                f'{context["transaction_id"]}-{rule_id}'
            ),

            "transaction_id":
                context["transaction_id"],

            "parent_transaction_id":
                context["parent_transaction_id"],

            "policy_id":
                candidate["policy_id"],

            "policy_version":
                candidate["policy_version"],

            "requirement_id":
                requirement_id,

            "evaluation_rule_id":
                rule_id,

            "evaluation_configuration_id":
                config["configuration_id"],

            "evaluation_configuration_version":
                config["version"],

            "evaluation_method":
                rule["method"],

            "evidence_references":
                evidence.references,

            "dependency_evaluation_ids":
                dependency_ids,

            "evaluated_at":
                utc_now(),

            **result,
        }

    from evaluation_summary import summarize_evaluations

    evaluation_summary = summarize_evaluations(
        list(previous.values())
    )

    evaluation_result = {
        "transaction_id":
            context["transaction_id"],

        "parent_transaction_id":
            context["parent_transaction_id"],

        "evaluation_configuration_id":
            config["configuration_id"],

        "evaluation_configuration_version":
            config["version"],

        "evaluations":
            list(previous.values()),

        "requirements_not_selected_by_activity":
            binding["requirements_not_selected_by_activity"],

        "evaluation_summary":
            evaluation_summary,

        "overall_evaluation_performed":
            True,

        "execution_decision_performed":
            False,

        "execution_authorized":
            False,

        "operational_use_authorized":
            False,
    }

    from evaluated_context import build_evaluated_context

    evaluation_result["evaluated_context"] = (
        build_evaluated_context(
            context,
            Evidence(facts),
        )
    )
    
    from decision import generate_decision

    evaluation_result["decision"] = generate_decision(
        evaluation_result
    )

    evaluation_result["execution_decision_performed"] = (
        evaluation_result["decision"]["execution_decision_performed"]
    )

    from authority import generate_authority

    evaluation_result["authority"] = generate_authority(
        evaluation_result
    )

    return evaluation_result


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "context",
        type=Path
    )

    parser.add_argument(
        "binding",
        type=Path
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG
    )

    parser.add_argument(
        "--mock-response",
        type=Path,
        help="Use a predefined AI response for simulation only."
    )

    args = parser.parse_args()

    try:

        context = json.loads(
            args.context.read_text(encoding="utf-8")
        )

        binding = json.loads(
            args.binding.read_text(encoding="utf-8")
        )

        adapter = None

        if args.mock_response is not None:
            from ai_evaluation_adapter import MockEvaluationAdapter

            mock_response = json.loads(
                args.mock_response.read_text(encoding="utf-8")
            )

            adapter = MockEvaluationAdapter(mock_response)

        result = evaluate(
            context,
            binding,
            args.config.resolve(),
            adapter=adapter
        )

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False
            )
        )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        yaml.YAMLError
    ) as exc:

        parser.exit(
            2,
            f"Evaluation error: {exc}\n"
        )


if __name__ == "__main__":
    main()
