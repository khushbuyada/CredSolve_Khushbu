"""Platform configuration and environment settings."""

from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    app_name: str = "Resolvr — Autonomous AI Product & Engineering Agent"
    database_url: str = f"sqlite:///{(DATA_DIR / 'resolvr.db').as_posix()}"
    sandbox_dir: Path = ROOT_DIR / "sandbox_app"
    shadow_sandboxes_dir: Path = DATA_DIR / "sandboxes"

    # LLM settings: 'auto' picks Gemini/OpenAI if key is configured, else 'simulated'
    llm_provider: str = os.getenv("RESOLVR_LLM_PROVIDER", "auto")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    max_agent_steps: int = 8
    tool_timeout_sec: int = 20

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
settings.shadow_sandboxes_dir.mkdir(parents=True, exist_ok=True)
