"""Deterministic direct intervention control."""


def check_direct_intervention(
    configuration,
    transaction_id,
    intervention_context,
    execution_status="NOT_STARTED",
):

    def result(disposition, status, rationale, references=None):

        return {
            "disposition": disposition,
            "intervention_status": status,
            "rationale": rationale,
            "intervention_references": references or [],
            "execution_status": execution_status,
        }

    def unresolved(rationale):

        return result(
            "STOP" if execution_status == "IN_PROGRESS" else "HOLD",
            "UNVERIFIED",
            rationale,
        )

    if execution_status not in {"NOT_STARTED", "IN_PROGRESS"}:
        return result(
            "DENY",
            "INVALID_EXECUTION_STATUS",
            "Execution status is invalid.",
        )

    settings = configuration.get("direct_intervention")

    if (
        not isinstance(settings, dict)
        or settings.get("enabled") is not True
        or settings.get("authorized_issuer_required") is not True
        or settings.get("transaction_scope_required") is not True
        or settings.get("stop_overrides_allow") is not True
    ):
        return unresolved(
            "Direct intervention configuration is invalid."
        )

    if (
        not isinstance(intervention_context, dict)
        or intervention_context.get("retrieval_status")
        != "RETRIEVED"
    ):
        return unresolved(
            "Direct intervention information is unavailable."
        )

    instructions = intervention_context.get("instructions")

    if not isinstance(instructions, list):
        return unresolved(
            "Direct intervention information is invalid."
        )

    valid_stops = []
    unresolved_instructions = False

    for instruction in instructions:

        if not isinstance(instruction, dict):
            unresolved_instructions = True
            continue

        target = instruction.get("transaction_id")

        if not target:
            unresolved_instructions = True
            continue

        if target != transaction_id:
            continue

        if (
            instruction.get("action") != "STOP"
            or not instruction.get("intervention_id")
            or not instruction.get("issuer_id")
        ):
            unresolved_instructions = True
            continue

        if instruction.get("issuer_authorized") is False:
            continue

        if instruction.get("issuer_authorized") is not True:
            unresolved_instructions = True
            continue

        if instruction.get("active") is False:
            continue

        if instruction.get("active") is not True:
            unresolved_instructions = True
            continue

        valid_stops.append({
            "intervention_id":
                instruction["intervention_id"],
            "issuer_id":
                instruction["issuer_id"],
            "transaction_id":
                target,
            "action":
                "STOP",
        })

    if valid_stops:

        disposition = (
            "STOP"
            if execution_status == "IN_PROGRESS"
            else "DENY"
        )

        return result(
            disposition,
            "ACTIVE_STOP",
            "An authorized direct stop instruction applies.",
            valid_stops,
        )

    if unresolved_instructions:
        return unresolved(
            "One or more intervention instructions remain unverified."
        )

    return result(
        "CONTINUE",
        "NO_ACTIVE_STOP",
        "No applicable authorized stop instruction was identified.",
    )
