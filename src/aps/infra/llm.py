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
