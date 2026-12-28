"""Simulated execution lifecycle for Project Sakura."""

from datetime import datetime, timezone

from pre_execution_check import perform_pre_execution_check
from runtime_execution_control import monitor_runtime_execution


def timestamp():

    return datetime.now(timezone.utc).isoformat()


def run_execution_lifecycle(
    configuration,
    evaluation_result,
    boundary_result,
    execution_context_provider,
    intervention_context_provider,
    simulated_execution,
    max_steps=10,
):

    transaction_id = evaluation_result.get("transaction_id")

    result = {
        "transaction_id": transaction_id,
        "execution_mode": "SIMULATED",
        "execution_disposition": None,
        "execution_status": "NOT_STARTED",
        "execution_authorized": False,
        "operational_use_authorized": False,
        "started_at": None,
        "ended_at": None,
        "pre_execution_result": None,
        "runtime_results": [],
        "step_results": [],
        "outcome": None,
        "human_intervention_required": False,
        "errors": [],
    }

    def finish(disposition, status, outcome):

        result["execution_disposition"] = disposition
        result["execution_status"] = status
        result["outcome"] = outcome
        result["ended_at"] = timestamp()

        return result

    if type(max_steps) is not int or max_steps < 1:

        return finish(
            "DENY",
            "NOT_STARTED",
            "INVALID_EXECUTION_CONFIGURATION",
        )

    pre_execution = perform_pre_execution_check(
        configuration,
        evaluation_result,
        boundary_result,
        execution_context_provider,
        intervention_context_provider,
    )

    result["pre_execution_result"] = pre_execution

    disposition = pre_execution["execution_disposition"]

    if disposition != "ALLOW":

        return finish(
            disposition,
            "NOT_STARTED",
            "EXECUTION_NOT_PERFORMED",
        )

    def stop_and_finish(runtime):

        result["runtime_results"].append(runtime)

        result["human_intervention_required"] = (
            runtime["human_intervention_required"]
        )

        return finish(
            "STOP",
            runtime["execution_status"],
            "EXECUTION_INTERRUPTED",
        )

    def monitor(provider):

        return monitor_runtime_execution(
            configuration,
            transaction_id,
            provider,
            simulated_execution.stop,
            simulated_execution.verify_safe_state,
        )

    def force_stop():

        def unavailable():

            raise RuntimeError(
                "Execution continuation is not permitted."
            )

        return stop_and_finish(
            monitor(unavailable)
        )

    try:

        result["started_at"] = timestamp()

        result["execution_status"] = "START_UNCONFIRMED"

        started = simulated_execution.start(
            transaction_id
        )

        if started is not True:

            result["errors"].append({
                "stage": "EXECUTION_START",
                "error_type": "START_NOT_CONFIRMED",
            })

            return force_stop()

        result["execution_status"] = "IN_PROGRESS"

        for step_number in range(1, max_steps + 1):

            runtime = monitor(
                intervention_context_provider
            )

            if runtime["execution_disposition"] != "CONTINUE":

                return stop_and_finish(runtime)

            result["runtime_results"].append(runtime)

            step = simulated_execution.step(
                transaction_id
            )

            if not isinstance(step, dict):

                raise ValueError(
                    "Invalid execution step result."
                )

            step_status = step.get("status")

            if step_status not in {
                "IN_PROGRESS",
                "COMPLETED",
            }:

                raise ValueError(
                    "Invalid execution step status."
                )

            result["step_results"].append({
                "step_number": step_number,
                "recorded_at": timestamp(),
                "result": step,
            })

            if step_status == "COMPLETED":

                return finish(
                    "ALLOW",
                    "COMPLETED",
                    "SIMULATED_EXECUTION_COMPLETED",
                )

        result["errors"].append({
            "stage": "EXECUTION_LIMIT",
            "error_type": "MAX_STEPS_EXCEEDED",
        })

        return force_stop()

    except Exception as error:

        result["errors"].append({
            "stage": "SIMULATED_EXECUTION",
            "error_type": type(error).__name__,
        })

        return force_stop()
