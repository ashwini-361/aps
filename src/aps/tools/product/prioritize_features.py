"""prioritize_features — derive features from pains and rank them (severity → MoSCoW).

Deterministic: one feature per pain point (priority from severity), plus table-stakes
features shared across competitors. A **feature floor** (W3) then guards the thin-PRD
problem: when too few features were derived but real competitive signal exists, it
promotes single-competitor capabilities as candidate differentiators — it never fabricates,
so a genuinely sparse space still yields an honestly short PRD. No LLM, no network.
"""
from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, Field

from aps.tools.base import BaseTool
from aps.state.models import ToolResult, PainPoint, Competitor, Feature, Severity
from aps.tools.analysis._text import clean_label

_PRI = {Severity.HIGH: "Must", Severity.MED: "Should", Severity.LOW: "Could"}


class Args(BaseModel):
    pain_points: list[PainPoint] = Field(default_factory=list)
    competitors: list[Competitor] = Field(default_factory=list)
    max_features: int = Field(12, ge=1, le=30)
    min_features: int = Field(3, ge=1, le=30,
                              description="floor: promote real competitor signal up to this many")


class PrioritizeFeatures(BaseTool):
    name = "prioritize_features"
    namespace = "product"
    description = (
        "Derive candidate features from pain points and prioritize them with a MoSCoW "
        "label inferred from pain severity (high→Must, med→Should, low→Could). Adds "
        "table-stakes features common across competitors, and—when few features result "
        "but real competitive signal exists—promotes single-competitor capabilities so "
        "the PRD isn't a one-feature doc. Never fabricates features."
    )
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        feats: list[Feature] = []
        seen: set[str] = set()

        def add(feature: Feature) -> None:
            key = feature.title.lower()
            if key not in seen and len(feats) < args.max_features:
                seen.add(key)
                feats.append(feature)

        # 1) one feature per pain — clean_label keeps the title a short capability phrase
        #    instead of pasting a raw, truncated issue body ("Solve: ## Feature Request…"),
        #    which otherwise cascades into junk TRD entities and API paths.
        for p in args.pain_points:
            add(Feature(title=clean_label(p.text),
                        description=f"Addresses the user pain: '{p.text}'.",
                        priority=_PRI.get(p.severity, "Should")))

        # 2) table-stakes: capabilities offered by 2+ competitors
        common: Counter = Counter()
        for c in args.competitors:
            for f in c.features:
                label = f.strip().lower()[:50]
                if label:
                    common[label] += 1
        for label, n in common.most_common():
            if n >= 2:
                add(Feature(title=f"Table stakes: {label}",
                            description=f"Offered by {n} competitors; expected baseline.",
                            priority="Should"))

        # 3) feature floor (W3): if still thin, promote single-competitor capabilities as
        #    candidate differentiators — real signal, never invented. If none exist, the PRD
        #    stays honestly short (the eval records the thinness rather than masking it).
        if len(feats) < args.min_features:
            for label, n in common.most_common():
                if len(feats) >= args.min_features:
                    break
                add(Feature(title=f"Differentiator: {label}",
                            description=f"Capability seen in the competitive set ({n}×); "
                                        f"candidate parity/differentiator feature.",
                            priority="Could"))

        order = {"Must": 0, "Should": 1, "Could": 2, "Won't": 3}
        feats.sort(key=lambda f: order.get(f.priority, 1))
        return ToolResult(ok=True, payload=feats)


TOOL = PrioritizeFeatures()

if __name__ == "__main__":
    import json
    out = TOOL.run(pain_points=[PainPoint(text="parser drops PDFs", severity="high").model_dump()],
                   competitors=[Competitor(name="A", features=["export", "sync"]).model_dump(),
                                Competitor(name="B", features=["analytics"]).model_dump()])
    print(json.dumps(out.model_dump(), indent=2, default=str))
