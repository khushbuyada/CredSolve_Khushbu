"""LLM provider factory supporting live OpenAI, live Gemini, and offline simulated agentic reasoning."""

from __future__ import annotations

from backend.config import settings
from backend.llm.base import LLMProvider
from backend.llm.simulated_provider import SimulatedReasoningProvider


def get_llm_provider(force_mode: str | None = None) -> LLMProvider:
    mode = (force_mode or settings.llm_provider or "auto").lower()
    if mode == "simulated":
        return SimulatedReasoningProvider()
    if mode in ("openai", "auto") and settings.openai_api_key:
        from backend.llm.openai_provider import OpenAIProvider

        return OpenAIProvider()
    if mode in ("gemini", "auto") and settings.gemini_api_key:
        from backend.llm.gemini_provider import GeminiProvider

        return GeminiProvider()
    return SimulatedReasoningProvider()
