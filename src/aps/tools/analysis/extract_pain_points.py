"""extract_pain_points — mine user complaints/frustrations from evidence.

Scans evidence text for pain cues, emits typed PainPoint objects with a severity and
the source Evidence attached. Deterministic lexicon pass — no LLM, no network.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from aps.tools.base import BaseTool
from aps.state.models import ToolResult, Evidence, PainPoint, Severity
from aps.tools.analysis._text import as_evidence_list, evidence_text, clean_label

_HIGH = ("unusable", "broken", "crash", "terrible", "awful", "hate", "waste",
         "blocker", "useless", "nightmare", "infuriating")
_MED = ("annoying", "slow", "confusing", "missing", "lacks", "lack of", "wish",
        "frustrat", "difficult", "painful", "pain point", "cumbersome", "tedious",
        "can't", "cannot", "doesn't work", "no way to", "hard to")


class Args(BaseModel):
    evidence: list[Evidence] = Field(default_factory=list)
    max_points: int = Field(15, ge=1, le=50)


class ExtractPainPoints(BaseTool):
    name = "extract_pain_points"
    namespace = "analysis"
    description = (
        "Extract concrete user pain points from gathered evidence, each tagged with a "
        "severity and linked to its source. Use during compression to turn raw forum/"
        "issue text into the structured pains that drive the PRD."
    )
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        ev = as_evidence_list(args.evidence)
        points: list[PainPoint] = []
        seen: set[str] = set()
        for e in ev:
            text = evidence_text(e)
            low = text.lower()
            sev = None
            if any(c in low for c in _HIGH):
                sev = Severity.HIGH
            elif any(c in low for c in _MED):
                sev = Severity.MED
            if sev is None:
                continue
            summary = clean_label(e.snippet or e.title or "")
            key = summary.lower()[:60]
            if not summary or key in seen:
                continue
            seen.add(key)
            points.append(PainPoint(text=summary, severity=sev, source_evidence=[e]))
            if len(points) >= args.max_points:
                break
        # surface highest severity first
        order = {Severity.HIGH: 0, Severity.MED: 1, Severity.LOW: 2}
        points.sort(key=lambda p: order[p.severity])
        return ToolResult(ok=True, payload=points, evidence=ev)


TOOL = ExtractPainPoints()

if __name__ == "__main__":
    import json
    e = [Evidence(source="reddit", url="https://r/1", title="rant",
                  snippet="The parser is broken and keeps dropping my resume, I hate it."),
         Evidence(source="hackernews", url="https://h/2", title="meh",
                  snippet="It's a bit slow and the export is missing.")]
    out = TOOL.run(evidence=[x.model_dump() for x in e])
    print(json.dumps(out.model_dump(), indent=2, default=str))
