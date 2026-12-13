"""Google Gemini live LLM provider with JSON-structured ReAct tool calling."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

import google.generativeai as genai

from backend.config import settings
from backend.llm.base import LLMProvider, LLMResponse, ToolCallRequest, estimate_cost_usd
from backend.llm.openai_provider import _extract_json


class GeminiProvider(LLMProvider):
    mode = "live_gemini"

    def __init__(self) -> None:
        self.model_name = settings.gemini_model
        genai.configure(api_key=settings.gemini_api_key)
        self.model = genai.GenerativeModel(self.model_name)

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
        prompt = (
            f"{system_prompt}\n\n"
            "Available tools (JSON schema):\n"
            f"{json.dumps([t['function'] for t in tool_schemas], indent=2)}\n\n"
            "To invoke one or more tools, respond ONLY with JSON:\n"
            '{"tool_calls": [{"name": "<tool_name>", "arguments": {...}}]}\n'
            "Otherwise respond ONLY with the final decision JSON object.\n\n"
            f"Context:\n{json.dumps(context_payload, default=str)}\n\n"
            f"Tool observations so far:\n{json.dumps(tool_observations, default=str)[:6000]}"
        )
        resp = self.model.generate_content(prompt)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        raw = getattr(resp, "text", "") or "{}"
        parsed = _extract_json(raw)

        meta = getattr(resp, "usage_metadata", None)
        in_tok = int(getattr(meta, "prompt_token_count", 0) or len(prompt) // 4)
        out_tok = int(getattr(meta, "candidates_token_count", 0) or len(raw) // 4)

        if isinstance(parsed.get("tool_calls"), list) and parsed["tool_calls"]:
            calls = [
                ToolCallRequest(
                    id=f"gem-{uuid.uuid4().hex[:8]}",
                    name=tc["name"],
                    arguments=tc.get("arguments", {}),
                )
                for tc in parsed["tool_calls"]
            ]
            return LLMResponse(
                provider_mode=self.mode,
                model_name=self.model_name,
                tool_calls=calls,
                raw_text=raw,
                input_tokens=in_tok,
                output_tokens=out_tok,
                cost_usd=estimate_cost_usd(self.model_name, in_tok, out_tok),
                latency_ms=latency_ms,
            )

        return LLMResponse(
            provider_mode=self.mode,
            model_name=self.model_name,
            decision=parsed,
            raw_text=raw,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=estimate_cost_usd(self.model_name, in_tok, out_tok),
            latency_ms=latency_ms,
        )
