"""LLM-provider rate limiting (Req-4). NOT a counted tool — platform capability.

Free model endpoints cap requests/minute (NIM ~40 RPM; Gemini free quota). `infra/http`
only throttles retrieval *hosts* — model calls go through LangChain and were unthrottled.
That bites once research fan-out fires `plan_subtopics` + N parallel sub-researchers
concurrently: a burst sails past the cap and 429s mid-demo.

`acquire_llm()` blocks just long enough to stay under `settings.llm_rpm` before each model
invoke. It reuses the same token-bucket as the HTTP limiter and is thread-safe (the fan-out
runs sub-researchers in a ThreadPoolExecutor). Pair it with `with_retry` so a 429 is both
throttled ahead of time and backed off if it still slips through.
"""
from __future__ import annotations

import os

from aps.infra.rate_limiter import RateLimiter
from aps.infra.logging import get_logger
from aps.config.settings import get_settings

_LOG = get_logger("aps.llm")
_LIMITER: RateLimiter | None = None


def _limiter() -> RateLimiter:
    global _LIMITER
    if _LIMITER is None:
        _LIMITER = RateLimiter(rpm=get_settings().llm_rpm)
    return _LIMITER


def acquire_llm(source: str = "llm") -> float:
    """Block to honor the LLM RPM cap before a model call. Returns seconds waited."""
    waited = _limiter().acquire(source)
    if waited > 0:
        _LOG.debug("llm_rate_limit_wait", seconds=round(waited, 2), source=source)
    return waited


def has_llm_key() -> bool:
    """True if a key for the configured provider is present in the environment."""
    if get_settings().model_provider == "gemini":
        return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    return bool(os.environ.get("NVIDIA_API_KEY"))


def preflight_check() -> tuple[bool, str | None]:
    """Validate the LLM provider is usable before a run.

    - No key set at all -> (False, "no LLM key set") with NO network call (keeps offline/CI
      hermetic; the caller treats this as the keyless degrade path, not a hard failure).
    - Key present -> one tiny ping; (True, None) on success, (False, <error>) on failure
      (e.g. a 401 from a wrong/expired key) so the caller can fail fast instead of running
      the whole pipeline and silently degrading to the fixture.
    """
    if not has_llm_key():
        return (False, "no LLM key set")
    try:
        from aps.config.settings import get_chat_model
        from langchain_core.messages import HumanMessage
        get_chat_model(temperature=0).invoke([HumanMessage("ping")])
        return (True, None)
    except Exception as e:
        return (False, f"{type(e).__name__}: {str(e)[:160]}")
