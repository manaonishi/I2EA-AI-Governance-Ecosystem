"""Provider-independent interface for AI-based evaluation."""

import json

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AIEvaluationRequest:
    prompt: str
    evaluation_input: dict
    output_schema: dict


@dataclass(frozen=True)
class AIEvaluationResponse:
    evaluator_model_id: str
    evaluator_model_version: str
    raw_output: str
    evaluation_mode: str


class AIEvaluationAdapter(Protocol):

    def evaluate(
        self,
        request: AIEvaluationRequest,
    ) -> AIEvaluationResponse:
        ...


class MockEvaluationAdapter:
    """Return a predefined response for integration testing."""

    def __init__(self, predefined_output: dict):
        self._raw_output = json.dumps(
            predefined_output,
            ensure_ascii=False,
        )

    def evaluate(
        self,
        request: AIEvaluationRequest,
    ) -> AIEvaluationResponse:

        return AIEvaluationResponse(
            evaluator_model_id="MOCK",
            evaluator_model_version="1.0",
            raw_output=self._raw_output,
            evaluation_mode="SIMULATED",
        )
