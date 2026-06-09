"""aps.config.settings — one switch flips the whole system between free providers.

Owned by P1. Reads .env (see .env.example). Pydantic-settings.
"""
from __future__ import annotations
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APS_", extra="ignore")

    # provider: "gemini" (default) | "nim"
    model_provider: str = "gemini"
    gemini_model: str = "gemini-1.5-flash"   # adjust to current free model
    nim_model: str = "meta/llama-3.1-8b-instruct"

    # limits (TRD C1-C5)
    max_tool_calls_per_run: int = 40
    max_tool_calls_per_agent: int = 12
    tools_visible_per_agent: int = 20

    # demo resilience
    allow_fixture_fallback: bool = True

    # api auth
    api_key: str = "dev-key"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_chat_model(temperature: float = 0.2):
    """Return a LangChain chat model bound to the configured free provider.

    P1 implements. Gemini default; NIM fallback. Both support bind_tools.
    """
    s = get_settings()
    if s.model_provider == "gemini":
        # from langchain_google_genai import ChatGoogleGenerativeAI
        # return ChatGoogleGenerativeAI(model=s.gemini_model, temperature=temperature)
        raise NotImplementedError("P1: wire ChatGoogleGenerativeAI here")
    else:
        # from langchain_openai import ChatOpenAI  # NIM is OpenAI-compatible
        # return ChatOpenAI(model=s.nim_model, base_url="https://integrate.api.nvidia.com/v1", ...)
        raise NotImplementedError("P1: wire NIM (OpenAI-compatible) here")
