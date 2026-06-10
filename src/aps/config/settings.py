"""aps.config.settings — one switch flips the whole system between free providers.

Owned by P1. Reads .env (see .env.example). Pydantic-settings.

ODR extracted: centralized model config + per-role model variants.
Their provider switch lived in Configuration.research_model etc.; ours lives here.
"""
from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env into os.environ once, at first import of config. pydantic-settings only
# maps its own APS_* fields; the model factory and every source-key tool read raw
# os.getenv("NVIDIA_API_KEY" / "TAVILY_API_KEY" / ...), so they need the real env
# populated. override=False ⇒ a real OS env var still wins over the .env file.
#
# Skipped under pytest: the suite must stay hermetic/offline (conftest.py), so it must
# never pick up real provider keys from a local .env — that would turn unit tests into
# live network calls and break the "degrades to stub without keys" contract.
try:
    if "pytest" not in sys.modules:
        from dotenv import load_dotenv
        _ENV_PATH = Path(__file__).resolve().parents[3] / ".env"  # aps/.env
        load_dotenv(_ENV_PATH if _ENV_PATH.exists() else None, override=False)
except Exception:  # python-dotenv absent or unreadable .env — fall back to real env
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APS_",
        extra="ignore",
    )

    # ── provider ────────────────────────────────────────────────────────────
    # "gemini" (default, free tier) | "nim" (NVIDIA NIM, OpenAI-compatible)
    model_provider: str = "gemini"

    # Gemini free-tier model IDs (update when Google rotates free quotas)
    gemini_model: str = "gemini-2.0-flash"          # main agent model
    gemini_compression_model: str = "gemini-2.0-flash"   # ODR: separate compression model

    # NIM fallback — OpenAI-compatible endpoint.
    # nemotron-nano-9b-v2: small, free endpoint, tagged for reasoning+agentic tasks —
    # cheap enough to run the 30-call loop dozens of times while developing (recommended dev model).
    nim_model: str = "nvidia/nvidia-nemotron-nano-9b-v2"
    nim_base_url: str = "https://integrate.api.nvidia.com/v1"

    # ── recursion / concurrency limits (TRD C1-C5) ─────────────────────────
    max_tool_calls_per_run: int = 40
    max_tool_calls_per_agent: int = 12   # ODR: max_react_tool_calls = 10
    max_concurrent_researchers: int = 3  # ODR: max_concurrent_research_units = 5
    tools_visible_per_agent: int = 20    # ADR-0005
    llm_rpm: int = 30                    # throttle model calls under NIM's ~40 RPM free cap

    # ── demo resilience ─────────────────────────────────────────────────────
    allow_fixture_fallback: bool = True

    # ── api auth ─────────────────────────────────────────────────────────────
    api_key: str = "dev-key"


@lru_cache
def get_settings() -> Settings:
    return Settings()


# ── model factory ────────────────────────────────────────────────────────────

def get_chat_model(temperature: float = 0.2, *, role: str = "default"):
    """Return a LangChain chat model for the configured provider.

    role: "default" | "compression"  — mirrors ODR's per-role model separation.
    Provider is a single config line (APS_MODEL_PROVIDER). Both branches support
    bind_tools() so the tool loop in agents works identically on either.
    """
    s = get_settings()

    if s.model_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        # LangChain reads GOOGLE_API_KEY; we also accept GEMINI_API_KEY as alias.
        api_key = (
            os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or ""
        )
        model_id = (
            s.gemini_compression_model if role == "compression" else s.gemini_model
        )
        kwargs = {"model": model_id, "temperature": temperature}
        if api_key:
            kwargs["google_api_key"] = api_key
        # when api_key is absent, LangChain reads GOOGLE_API_KEY/GEMINI_API_KEY from env
        return ChatGoogleGenerativeAI(**kwargs)

    # NIM — OpenAI-compatible endpoint
    from langchain_openai import ChatOpenAI

    api_key = os.environ.get("NVIDIA_API_KEY", "")
    model_id = s.nim_model
    return ChatOpenAI(
        model=model_id,
        base_url=s.nim_base_url,
        api_key=api_key or "placeholder",   # NIM rejects empty string
        temperature=temperature,
    )


def get_compression_model():
    """Convenience: model used in the compression/reduce node (ODR pattern)."""
    return get_chat_model(temperature=0.1, role="compression")
