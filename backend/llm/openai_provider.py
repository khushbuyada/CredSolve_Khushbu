"""OpenAI / OpenAI-compatible live LLM provider with function calling."""

from __future__ import annotations

import json
import time
from typing import Any

from openai import OpenAI

from backend.config import settings
from backend.llm.base import LLMProvider, LLMResponse, ToolCallRequest, estimate_cost_usd


class OpenAIProvider(LLMProvider):
    mode = "live_openai"

    def __init__(self) -> None:
        self.model_name = settings.openai_model
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    def step(
        self,
        *,
        system_prompt: str,
        context_payload: dict[str, Any],
        tool_schemas: list[dict[str, Any]],
        tool_observations: list[dict[str, Any]],
        step_index: int,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(context_payload, default=str)},
        ]
        for obs in tool_observations:
            messages.append(
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": obs["call_id"],
                            "type": "function",
                            "function": {
                                "name": obs["tool"],
                                "arguments": json.dumps(obs["args"]),
                            },
                        }
                    ],
                }
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": obs["call_id"],
                    "content": json.dumps(obs["result"], default=str)[:4000],
                }
            )

        resp = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            tools=tool_schemas,
            tool_choice="auto",
            temperature=0.1,
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        msg = resp.choices[0].message
        usage = resp.usage
        in_tok = usage.prompt_tokens if usage else 0
        out_tok = usage.completion_tokens if usage else 0

        if msg.tool_calls:
            calls = []
            for tc in msg.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                calls.append(ToolCallRequest(id=tc.id, name=tc.function.name, arguments=args))
            return LLMResponse(
                provider_mode=self.mode,
                model_name=self.model_name,
                tool_calls=calls,
                input_tokens=in_tok,
                output_tokens=out_tok,
                cost_usd=estimate_cost_usd(self.model_name, in_tok, out_tok),
                latency_ms=latency_ms,
            )

        raw = msg.content or "{}"
        decision = _extract_json(raw)
        return LLMResponse(
            provider_mode=self.mode,
            model_name=self.model_name,
            decision=decision,
            raw_text=raw,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=estimate_cost_usd(self.model_name, in_tok, out_tok),
            latency_ms=latency_ms,
        )


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1].split("```", 1)[0].strip()
    try:
        return json.loads(cleaned)
    except Exception:
        return {
            "classification": "pending",
            "confidence": 0.5,
            "classification_reason": "Parsed plain-text LLM response.",
            "next_status": "awaiting_info",
            "reply_markdown": text,
            "follow_up_questions": [],
            "belief_updates": {},
        }
