"""Simulated execution component for Project Sakura."""

from datetime import datetime, timezone


class SimulatedExecution:

    def __init__(self, total_steps=3):

        if type(total_steps) is not int or total_steps < 1:
            raise ValueError("Invalid number of execution steps.")

        self.total_steps = total_steps
        self.completed_steps = 0
        self.transaction_id = None
        self.status = "NOT_STARTED"
        self.events = []

    def record_event(self, event_type):

        self.events.append({
            "transaction_id": self.transaction_id,
            "event_type": event_type,
            "execution_status": self.status,
            "completed_steps": self.completed_steps,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "execution_mode": "SIMULATED",
        })

    def start(self, transaction_id):

        if not isinstance(transaction_id, str):
            return False

        if not transaction_id.strip():
            return False

        if self.status != "NOT_STARTED":
            return False

        self.transaction_id = transaction_id
        self.status = "IN_PROGRESS"

        self.record_event("EXECUTION_STARTED")

        return True

    def step(self, transaction_id):

        if transaction_id != self.transaction_id:
            raise ValueError("Transaction identifier mismatch.")

        if self.status != "IN_PROGRESS":
            raise RuntimeError("Execution is not in progress.")

        self.completed_steps += 1

        if self.completed_steps >= self.total_steps:

            self.status = "COMPLETED"

            self.record_event("EXECUTION_COMPLETED")

        else:

            self.record_event("EXECUTION_STEP_COMPLETED")

        return {
            "transaction_id": self.transaction_id,
            "status": self.status,
            "completed_steps": self.completed_steps,
            "total_steps": self.total_steps,
            "execution_mode": "SIMULATED",
            "external_action_performed": False,
        }

    def stop(self, transaction_id):

        if transaction_id != self.transaction_id:
            return False

        if self.status == "STOPPED":
            return True

        if self.status != "IN_PROGRESS":
            return False

        self.status = "STOPPED"

        self.record_event("EXECUTION_STOPPED")

        return True

    def verify_safe_state(self, transaction_id):

        if transaction_id != self.transaction_id:
            return False

        if self.status != "STOPPED":
            return False

        self.record_event("SIMULATED_SAFE_STATE_CONFIRMED")

        return True
