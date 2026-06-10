"""_text — shared, dependency-free text helpers for the analysis tools.

Leading underscore → the registry skips this module (it isn't a tool). Everything
here is deterministic: analysis tools are mechanical operations over retrieved data,
not LLM calls (the model-driven judgment lives at the agent layer).
"""
from __future__ import annotations

import re

_WORD = re.compile(r"[a-z][a-z0-9+\-]{2,}")

STOPWORDS = set("""
the a an and or but if then this that these those for to of in on at by with from as is
are was were be been being it its do does did have has had not no you your i we they he she
will would can could should about into over under more most some any all out up down can't
just like get got use using used able new one two via per etc com www https http
""".split())


def tokenize(text: str) -> list[str]:
    return [w for w in _WORD.findall((text or "").lower()) if w not in STOPWORDS]


def evidence_text(e) -> str:
    """Combined searchable text for one Evidence (works for objects or dicts)."""
    if isinstance(e, dict):
        return f"{e.get('title') or ''} {e.get('snippet') or ''}"
    return f"{getattr(e, 'title', '') or ''} {getattr(e, 'snippet', '') or ''}"


def as_evidence_list(items):
    """Coerce a list of dicts/Evidence into Evidence objects."""
    from aps.state.models import Evidence
    out = []
    for it in items or []:
        if isinstance(it, Evidence):
            out.append(it)
        elif isinstance(it, dict):
            try:
                out.append(Evidence(**it))
            except Exception:
                pass
    return out


def pluralize(word: str) -> str:
    """English pluralization good enough for REST collection names — never a bare double-s.

    'Resume'->'Resumes', 'Category'->'Categories', 'Class'->'Classes', 'Box'->'Boxes'.
    """
    w = (word or "").strip()
    if not w:
        return "items"
    low = w.lower()
    if low.endswith(("s", "x", "z", "ch", "sh")):
        return w + "es"
    if low.endswith("y") and len(w) > 1 and low[-2] not in "aeiou":
        return w[:-1] + "ies"
    return w + "s"
