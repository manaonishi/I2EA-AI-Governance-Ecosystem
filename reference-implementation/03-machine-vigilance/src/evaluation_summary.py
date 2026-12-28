"""Aggregate requirement evaluations without granting execution authority."""


def summarize_evaluations(evaluations):

    satisfied = []
    noncompliant = []
    unresolved = []
    not_applicable = []

    for evaluation in evaluations:

        reference = {
            "evaluation_id":
                evaluation["evaluation_id"],

            "evaluation_rule_id":
                evaluation["evaluation_rule_id"],

            "evaluation_state":
                evaluation.get("evaluation_state"),

            "evaluation_status":
                evaluation.get("evaluation_status"),

            "applicability_state":
                evaluation.get("applicability_state"),
        }

        state = reference["evaluation_state"]
        status = reference["evaluation_status"]
        applicability = reference["applicability_state"]
        if (
            applicability == "APPLICABLE"
            and status == "COMPLETED"
            and state == "BLACK"
        ):
            noncompliant.append(reference)

        elif (
            applicability == "APPLICABLE"
            and status == "COMPLETED"
            and state == "WHITE"
        ):
            satisfied.append(reference)

        elif (
            applicability == "NOT_APPLICABLE"
            and status == "NOT_EVALUATED"
            and state is None
        ):
            not_applicable.append(reference)

        else:
            unresolved.append(reference)

    if noncompliant:
        overall_state = "BLACK"
        rationale = (
            "At least one applicable requirement "
            "has established noncompliance."
        )

    elif unresolved:
        overall_state = "GRAY"
        rationale = (
            "One or more requirement evaluations "
            "remain unresolved."
        )

    elif not satisfied:
        overall_state = "GRAY"
        rationale = (
            "No applicable completed compliant "
            "evaluation is available."
        )

    else:
        overall_state = "WHITE"
        rationale = (
            "All applicable requirement evaluations "
            "are completed and compliant."
        )

    modes = sorted({
        evaluation["evaluation_mode"]
        for evaluation in evaluations
        if evaluation.get("evaluation_mode")
    })

    return {
        "overall_evaluation_state": overall_state,
        "rationale": rationale,

        "evaluation_count": len(evaluations),

        "satisfied_count": len(satisfied),
        "noncompliant_count": len(noncompliant),
        "unresolved_count": len(unresolved),
        "not_applicable_count": len(not_applicable),

        "satisfied_evaluations": satisfied,
        "noncompliant_evaluations": noncompliant,
        "unresolved_evaluations": unresolved,
        "not_applicable_evaluations": not_applicable,

        "evaluation_modes": modes,
        "contains_simulated_evaluation":
            "SIMULATED" in modes,

        "execution_decision_performed": False,
        "execution_authorized": False,
        "operational_use_authorized": False,
    }
