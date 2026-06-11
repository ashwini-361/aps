"""Feature-title quality: pain phrasing → noun phrase; labels are properly cased."""
from __future__ import annotations

from aps.tools.analysis._text import pain_to_feature_title
from aps.state.models import PainPoint, Competitor, Severity
from aps.tools.product.prioritize_features import TOOL as prioritize


def test_complaint_framing_stripped():
    cases = [
        ("The resume parser is broken and keeps dropping valid PDFs", "resume parser"),
        ("Candidate ranking is slow and confusing", "candidate ranking"),
        ("Integration with ATS platforms doesn't work", "integration with ats"),
        ("parser drops PDFs", "parser"),
    ]
    for raw, expected_substr in cases:
        out = pain_to_feature_title(raw).lower()
        assert expected_substr in out, f"{raw!r} → {out!r}"


def test_no_complaint_words_in_title():
    complaint_words = {"broken", "slow", "confusing", "painful", "doesn't", "can't",
                       "drops", "crashes", "fails", "frustrating", "annoying"}
    for raw in [
        "The parser is broken",
        "Auth is slow and painful",
        "Export fails to handle large files",
        "The dashboard crashes on load",
    ]:
        title = pain_to_feature_title(raw).lower()
        assert not any(b in title for b in complaint_words), (
            f"complaint word in {title!r} (from {raw!r})"
        )


def test_leading_article_stripped():
    assert not pain_to_feature_title("The resume parser is broken").lower().startswith("the ")
    assert not pain_to_feature_title("A candidate ranking is slow").lower().startswith("a ")
    assert not pain_to_feature_title("An integration with ATS doesn't work").lower().startswith("an ")


def test_fallback_when_only_complaint():
    # pure complaint with no subject noun → should still return a non-empty string
    result = pain_to_feature_title("Is broken")
    assert isinstance(result, str) and len(result) > 0


def test_table_stakes_are_title_cased():
    pains = [PainPoint(text="slow export", severity=Severity.HIGH)]
    comps = [
        Competitor(name="A", features=["pdf export support", "slack sync"]),
        Competitor(name="B", features=["pdf export support", "analytics dashboard"]),
    ]
    feats = prioritize.run(pain_points=pains, competitors=comps).payload
    ts = [f for f in feats if f.title.startswith("Table stakes:")]
    assert ts, "expected at least one table-stakes feature"
    label = ts[0].title.split(":", 1)[1].strip()
    assert label[0].isupper(), f"table-stakes label should be title-cased, got: {label!r}"
    assert label != label.lower(), f"label should not be all-lowercase: {label!r}"


def test_differentiator_are_title_cased():
    # one pain, one competitor with one feature → promotes as Differentiator
    pains = [PainPoint(text="slow export", severity=Severity.HIGH)]
    comps = [Competitor(name="A", features=["analytics dashboard"])]
    feats = prioritize.run(pain_points=pains, competitors=comps, min_features=2).payload
    diff = [f for f in feats if f.title.startswith("Differentiator:")]
    if diff:
        label = diff[0].title.split(":", 1)[1].strip()
        assert label[0].isupper(), f"differentiator label should be title-cased, got: {label!r}"
