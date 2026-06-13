"""Optional LLM relevance refinement for the research compression gate.

Deterministic lexical scoring (`tools/analysis/score_evidence_relevance`) is the always-on
backstop. When `APS_ENABLE_RELEVANCE_LLM` is set AND a model key is present AND we are NOT under
pytest, this rescues *borderline* evidence the lexical gate would drop — items that mention the
domain but score just under the cutoff — by asking the model which of them are genuinely about
the idea. It only ever ADDS items back (never removes a kept item), and any failure is a no-op,
so it can't break a working run.

Hermetic by construction: flag-off / no-key / under-pytest ⇒ returns `kept` unchanged, so the
test suite stays offline and deterministic. Ports ODR's compression-prompt idea ("keep only what
is relevant to the topic, discard the rest") to a keep/drop verdict over a small batch.
"""
from __future__ import annotations

import re
import sys

_SYS = (
    "You are a research relevance filter for a startup studio. Given a product idea and a numbered "
    "list of candidate evidence snippets, decide which snippets are genuinely about THAT idea's "
    "market, users, competitors, or problem space — and which are off-topic (they merely share a "
    "word). Reply with ONLY the numbers of the RELEVANT snippets, comma-separated (e.g. '1, 4'). "
    "Reply 'none' if none are relevant. No other text."
)


def _enabled(settings) -> bool:
    if not getattr(settings, "enable_relevance_llm", False):
        return False
    if "pytest" in sys.modules:          # keep the suite hermetic/offline
        return False
    try:
        from aps.infra.llm import has_llm_key
        return has_llm_key()
    except Exception:
        return False


def _parse_idxs(text: str, n: int) -> list[int]:
    if "none" in (text or "").lower():
        return []
    out: list[int] = []
    for tok in re.findall(r"\d+", text or ""):
        i = int(tok) - 1                  # 1-based in the prompt
        if 0 <= i < n and i not in out:
            out.append(i)
    return out


def refine(idea: str, all_evidence: list, kept: list, settings, *, min_score: float) -> list:
    """Rescue borderline (just-below-cutoff) evidence the lexical gate dropped. No-op unless
    enabled+keyed+not-pytest. Returns `kept` possibly extended with rescued items."""
    if not _enabled(settings):
        return kept
    kept_ids = {id(e) for e in kept}
    band_lo = max(0.0, min_score * 0.4)
    borderline = [e for e in all_evidence
                  if id(e) not in kept_ids and band_lo <= (e.relevance or 0.0) < min_score][:10]
    if not borderline:
        return kept
    try:
        from langchain_core.messages import SystemMessage, HumanMessage
        from aps.config.settings import get_chat_model
        from aps.infra.llm import acquire_llm
        lines = [f"{i + 1}. {(e.title or '').strip()} — {(e.snippet or '').strip()[:160]}"
                 for i, e in enumerate(borderline)]
        acquire_llm()
        resp = get_chat_model(temperature=0).invoke(
            [SystemMessage(_SYS), HumanMessage(f"Product idea: {idea}\n\nSnippets:\n" + "\n".join(lines))])
        text = resp.content if hasattr(resp, "content") else str(resp)
        rescued = [borderline[i] for i in _parse_idxs(str(text), len(borderline))]
        return kept + rescued
    except Exception:
        return kept
