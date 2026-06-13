"""Deterministic keyless research — real evidence with zero credentials (Phase C).

The LLM tool-loop needs a model to *select* tools, but several retrieval tools need no API
key at all. When there's no LLM key, instead of falling back to the labeled stub we call a
fixed set of no-key tools directly on the idea and compress their real output into a typed
`ResearchReturn`. That turns the worst failure mode (an incoherent stub package) into a
genuine — if simpler — grounded result any judge can reproduce with no credentials.

No LLM, deterministic. Each tool's args is just `query=<idea>`; sources that need exact
identifiers (PyPI/npm package names) are intentionally excluded.
"""
from __future__ import annotations

import importlib

from aps.state.models import Evidence, ResearchReturn
from aps.agents.research.agent import _compress

# No-key, free-text-query retrieval tools (each returns real data without any credential).
# (module path, extra kwargs) — `query=<idea>` is always passed.
_KEYLESS_TOOLS = (
    ("aps.tools.retrieval.hn_search", {"limit": 10}),
    ("aps.tools.retrieval.stackexchange_search", {"limit": 10}),
    ("aps.tools.retrieval.wikipedia_summary", {"limit": 3}),
    ("aps.tools.retrieval.arxiv_search", {"limit": 6}),
    ("aps.tools.retrieval.jobs_search", {"limit": 10}),
)


def _keyless_query(idea: str) -> str:
    """A focused query for the no-key path. With no model to formulate one, derive it from the
    idea's distinctive noun stems so the keyless tools retrieve on-topic evidence instead of
    matching on one stray word. Falls back to the raw idea when nothing distinctive survives."""
    try:
        from aps.tools.analysis._text import tokenize
        terms = tokenize(idea)           # stopword-stripped, lowercased key terms
        return " ".join(terms) if terms else idea
    except Exception:
        return idea


def keyless_research(idea: str) -> ResearchReturn:
    """Run the no-key retrieval tools directly on `idea` and compress to a ResearchReturn.

    Returns real (deterministic) evidence — `degraded` stays False; this is a genuine result,
    not the stub. A per-tool failure is skipped so one flaky source can't sink the run. The
    relevance gate in `_compress` then drops anything the broad keyless query pulled off-topic.
    """
    query = _keyless_query(idea)
    collected: list[Evidence] = []
    for mod_path, extra in _KEYLESS_TOOLS:
        try:
            tool = importlib.import_module(mod_path).TOOL
            res = tool.run(query=query, **extra)
            if res.ok:
                collected.extend(res.evidence)
        except Exception:
            continue
    return _compress(idea, collected)
