"""Abstract LLM provider interface with structured tool calling and cost accounting."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCallRequest:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    provider_mode: str
    model_name: str
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    decision: dict[str, Any] = field(default_factory=dict)
    raw_text: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


def estimate_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    rates = {
        "gpt-4o-mini": (0.15 / 1_000_000, 0.60 / 1_000_000),
        "gpt-4o": (2.50 / 1_000_000, 10.00 / 1_000_000),
        "gemini-2.0-flash": (0.10 / 1_000_000, 0.40 / 1_000_000),
        "simulated-reasoning-v1": (0.0, 0.0),
    }
    in_rate, out_rate = rates.get(model_name, (0.15 / 1_000_000, 0.60 / 1_000_000))
    return round(input_tokens * in_rate + output_tokens * out_rate, 6)


class LLMProvider(ABC):
    mode: str = "unknown"
    model_name: str = "unknown"

    @abstractmethod
    def step(
        self,
        *,
        system_prompt: str,
        context_payload: dict[str, Any],
        tool_schemas: list[dict[str, Any]],
        tool_observations: list[dict[str, Any]],
        step_index: int,
    ) -> LLMResponse:
        """Execute a single reasoning step: return tool calls or a structured final decision."""
