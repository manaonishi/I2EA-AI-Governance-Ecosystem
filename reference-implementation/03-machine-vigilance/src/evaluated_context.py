"""Preserve the evaluated execution context for boundary verification."""


def build_evaluated_context(context, evidence):

    def acquired_record(acquisition_id):

        fact = evidence.facts.get(acquisition_id)

        if not isinstance(fact, dict):
            return {}

        if fact.get("acquisition_status") != "RETRIEVED":
            return {}

        if fact.get("transaction_id") != context.get("transaction_id"):
            return {}

        records = fact.get("acquired_value")

        if (
            not isinstance(records, list)
            or len(records) != 1
            or not isinstance(records[0], dict)
        ):
            return {}

        return records[0]

    document = acquired_record("ACQ-010")
    content = acquired_record("ACQ-014")
    ai_system = acquired_record("ACQ-011")

    return {
        "transaction_id":
            context.get("transaction_id"),

        "employee_id":
            context.get("employee_id"),

        "ai_system_id":
            context.get("ai_system_id"),

        "model_id":
            ai_system.get("model_id"),

        "model_version":
            ai_system.get("model_version"),

        "device_id":
            context.get("device_id"),

        "activity":
            context.get("activity"),

        "project_id":
            context.get("project_id"),

        "folder_id":
            document.get("folder_id"),

        "document_id":
            document.get("document_id"),

        "document_version":
            document.get("document_version"),

        "artifact_sha256":
            content.get("content_hash"),

        "business_partner_id":
            context.get("business_partner_id"),

        "contact_id":
            context.get("contact_id"),

        "recipient_email":
            context.get("recipient_email"),
    }
