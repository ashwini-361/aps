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


# --------------------------------------------------------------------------- #
# clean_label — normalize raw issue/snippet text into a short, clean human label
# --------------------------------------------------------------------------- #
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")          # [text](url) -> text
_TAG = re.compile(r"<[^>]+>")                          # html tags
_MD = re.compile(r"[`*_>#~]+")                         # md emphasis/headers/quotes/code
_WS2 = re.compile(r"\s+")
_BOILERPLATE = re.compile(
    r"\b(solve|feature request|bug report|enhancement|checklist|prerequisites"
    r"|is your feature request related to a problem"
    r"|please\s+descr\w*|describe the (solution|alternatives?|bug|feature)"
    r"|additional context|steps to reproduce|to reproduce"
    r"|expected behaviou?r|actual behaviou?r|current behaviou?r"
    r"|hey\s+hn|show\s+hn|ask\s+hn|hi\s+(all|everyone|there|folks)|hello"
    r"|i\s+(built|made|created|wrote)|we\s+(built|made|created))\b[:.,\s\-]*",
    re.I,
)
_CLAUSE = re.compile(r"(?<=[.!?])\s|[\n;…—–]| - ")  # sentence / newline / ellipsis / dash


# --------------------------------------------------------------------------- #
# pain_to_feature_title — transform a complaint sentence into a feature noun phrase
# --------------------------------------------------------------------------- #
_ARTICLE_LEAD = re.compile(r"^(the\s+|a\s+(?=[a-zA-Z]{2,})|an\s+)", re.I)

# Where a pain sentence stops describing the domain and starts voicing the complaint.
# Everything from this match onward is dropped; what remains is the subject noun phrase.
_COMPLAINT_CUT = re.compile(
    r"\b("
    r"is\s+(broken|slow|missing|confusing|painful|hard|difficult|terrible|awful"
    r"|unusable|frustrating|annoying|unreliable|buggy|limited)"
    r"|are\s+(broken|slow|missing|confusing|painful|terrible|unusable|frustrating)"
    r"|doesn'?t\s+work|don'?t\s+work|won'?t\s+\w+"
    r"|can'?t\s+\w+|cannot\s+\w+"
    r"|(fails?|failing|failed)(\s+to)?"
    r"|keeps?\s+(dropping|crashing|failing|losing|breaking)"
    r"|(drops?|crashes?|breaks?)\s"
    r"|and\s+(we|i|you)\s+(waste|can'?t|lose|spend)"
    r")\b",
    re.I,
)


def pain_to_feature_title(text: str, max_words: int = 4) -> str:
    """Turn a pain-point sentence into a short product-feature noun phrase (no LLM).

    'The resume parser is broken and keeps dropping' → 'Resume Parser'
    'Integration with ATS platforms doesn't work'   → 'Integration with ATS'
    'Candidate ranking is slow and confusing'        → 'Candidate Ranking'
    """
    s = clean_label(text)                          # strip boilerplate/markdown first
    m = _COMPLAINT_CUT.search(s)
    if m:
        s = s[: m.start()].strip(" -–—:.,")       # drop from complaint signal onward
    s = _ARTICLE_LEAD.sub("", s).strip()           # strip leading "the / a / an"
    words = s.split()[:max_words]
    if not words:
        return clean_label(text, max_words=max_words)
    result = " ".join(words).strip(" -–—:.,")
    return (result[0].upper() + result[1:]) if result else clean_label(text, max_words=max_words)


def clean_label(text: str, max_words: int = 8, max_chars: int = 64) -> str:
    """Turn raw issue/snippet text into a short, clean label.

    Strips markdown/HTML and issue-template boilerplate ('Solve:', '## Feature Request:',
    'Please describe…'), takes the first clause, and truncates at a WORD boundary (never
    mid-word, so 'Please descr' can't become a 'Descr' entity). Deterministic; falls back to
    a trimmed snippet if nothing meaningful survives.
    """
    raw = text or ""
    s = _LINK.sub(r"\1", raw)
    s = _TAG.sub(" ", s)
    s = _MD.sub(" ", s)
    s = _BOILERPLATE.sub(" ", s)
    s = _WS2.sub(" ", s).strip(" -–—:•|.\t")
    parts = _CLAUSE.split(s)
    s = next((p.strip() for p in parts if any(c.isalpha() for c in p)), "").strip()
    if not s:
        s = _WS2.sub(" ", raw).strip()
    words = s.split()
    if len(words) > max_words:
        s = " ".join(words[:max_words])
    if len(s) > max_chars:
        s = (s[:max_chars].rsplit(" ", 1)[0] or s[:max_chars])
    s = s.strip(" -–—:•|.,").strip()
    if not s:
        return _WS2.sub(" ", raw).strip()[:max_chars]
    return s[0].upper() + s[1:]
