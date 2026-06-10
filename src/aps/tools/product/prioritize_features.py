"""prioritize_features — derive features from pains and rank them (severity → MoSCoW).

Deterministic: one feature per pain point, priority mapped from pain severity, plus a
table-stakes feature for any capability competitors all share. Returns typed Feature
objects with a MoSCoW/priority label. No LLM, no network.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from aps.tools.base import BaseTool
from aps.state.models import ToolResult, PainPoint, Competitor, Feature, Severity
from aps.tools.analysis._text import clean_label

_PRI = {Severity.HIGH: "Must", Severity.MED: "Should", Severity.LOW: "Could"}


class Args(BaseModel):
    pain_points: list[PainPoint] = Field(default_factory=list)
    competitors: list[Competitor] = Field(default_factory=list)
    max_features: int = Field(12, ge=1, le=30)


class PrioritizeFeatures(BaseTool):
    name = "prioritize_features"
    namespace = "product"
    description = (
        "Derive candidate features from pain points and prioritize them with a MoSCoW "
        "label inferred from pain severity (high→Must, med→Should, low→Could). Adds "
        "table-stakes features common across competitors. Use to build the PRD's ranked "
        "feature list straight from evidence."
    )
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        feats: list[Feature] = []
        for p in args.pain_points:
            label = clean_label(p.text)               # clean capability phrase, no "Solve: <raw issue body>"
            feats.append(Feature(
                title=label,
                description=f"Addresses the user pain: '{p.text}'.",
                priority=_PRI.get(p.severity, "Should"),
            ))
            if len(feats) >= args.max_features:
                break

        # table-stakes: features mentioned by 2+ competitors
        from collections import Counter
        common: Counter = Counter()
        for c in args.competitors:
            for f in c.features:
                common[f.strip().lower()[:50]] += 1
        for label, n in common.items():
            if n >= 2 and len(feats) < args.max_features:
                feats.append(Feature(title=f"Table stakes: {label}",
                                     description=f"Offered by {n} competitors; expected baseline.",
                                     priority="Should"))

        order = {"Must": 0, "Should": 1, "Could": 2, "Won't": 3}
        feats.sort(key=lambda f: order.get(f.priority, 1))
        return ToolResult(ok=True, payload=feats)


TOOL = PrioritizeFeatures()

if __name__ == "__main__":
    import json
    out = TOOL.run(pain_points=[PainPoint(text="parser drops PDFs", severity="high").model_dump()])
    print(json.dumps(out.model_dump(), indent=2, default=str))
