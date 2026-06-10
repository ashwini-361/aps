"""build_competitor_matrix — assemble a competitor comparison from evidence.

Groups evidence by the product/company behind it (registrable domain), pulls feature
claims and any pricing hint per competitor, and returns one Competitor row each — i.e.
the rows of a competitor × feature matrix. Research-source domains (github, reddit, hn,
wikipedia, arxiv, package registries) are skipped: they're where we *found* signal, not
competitors. Deterministic, no LLM, no network.
"""
from __future__ import annotations

import re

from pydantic import BaseModel, Field

from aps.tools.base import BaseTool
from aps.state.models import ToolResult, Evidence, Competitor
from aps.tools.analysis._text import as_evidence_list, evidence_text

# domains that are research sources, never "competitors"
_RESEARCH_HOSTS = (
    "github.com", "reddit.com", "news.ycombinator.com", "ycombinator.com",
    "wikipedia.org", "arxiv.org", "pypi.org", "npmjs.com", "stackexchange.com",
    "stackoverflow.com", "google.com", "example.com", "producthunt.com",
)
# Registrable names that are integrations / dev-or-source platforms / generic category or
# page words — never a competitor (this is what let Github, Zapier, Productivity slip in).
_DENY_NAMES = {
    # integrations / dev / source platforms
    "zapier", "ifttt", "make", "github", "gitlab", "bitbucket", "sourceforge",
    "npmjs", "pypi", "readthedocs", "gist",
    # generic category / page / chrome words
    "productivity", "tools", "tool", "apps", "app", "software", "platform", "platforms",
    "solutions", "solution", "blog", "docs", "doc", "help", "support", "about", "home",
    "index", "pricing", "features", "download", "downloads", "wiki",
    # social / community / content platforms — discussion ABOUT products, not products
    "linkedin", "twitter", "facebook", "instagram", "youtube", "tiktok", "medium",
    "dev", "hashnode", "substack", "quora", "discord", "slack", "telegram",
    "indiehackers", "hackernoon", "vimeo", "slideshare", "wordpress", "blogspot", "tumblr",
    # review / listing / directory / aggregator sites — they RANK products, aren't one
    "g2", "capterra", "getapp", "trustpilot", "trustradius", "crozdesk", "saashub",
    "alternativeto", "slant", "softwareadvice", "financesonline", "goodfirms", "clutch",
    "betalist", "appsumo", "stackshare", "crunchbase", "owler", "similarweb", "builtwith",
    "automateed", "toolify", "futurepedia", "futuretools", "theresanaiforthat", "aitools",
    # news / generic category-page words
    "techcrunch", "forbes", "wired", "venturebeat", "review", "reviews", "compare",
    "comparison", "best", "top", "alternatives", "list", "category", "directory",
    "marketplace", "news",
}
_FEATURE_CUES = ("support", "integrat", "offer", "feature", "allow", "enable",
                 "provide", "export", "import", "sync", "automat", "dashboard",
                 "api", "real-time", "collaborat", "template", "analytics", "search")
_PRICE = re.compile(r"(\$\s?\d[\d,]*(?:\.\d+)?\s?(?:/\s?(?:mo|month|yr|year|user|seat))?|free tier|freemium|free plan)", re.I)
_SPLIT = re.compile(r"[.!?\n;]")
_HOST = re.compile(r"^https?://(?:www\.)?([^/]+)", re.I)


def _competitor_name(url: str) -> str | None:
    m = _HOST.match(url or "")
    if not m:
        return None
    host = m.group(1).lower()
    if any(host == h or host.endswith("." + h) for h in _RESEARCH_HOSTS):
        return None
    label = host.split(":")[0].split(".")
    # registrable label: second-to-last segment for normal domains
    name = label[-2] if len(label) >= 2 else label[0]
    if not name or name.lower() in _DENY_NAMES:
        return None
    return name.replace("-", " ").title()


class Args(BaseModel):
    evidence: list[Evidence] = Field(default_factory=list)
    competitors: list[str] = Field(default_factory=list,
                                   description="optional explicit competitor names to seed rows")
    max_competitors: int = Field(8, ge=1, le=25)
    max_features_each: int = Field(6, ge=1, le=20)


class BuildCompetitorMatrix(BaseTool):
    name = "build_competitor_matrix"
    namespace = "analysis"
    description = (
        "Build a competitor comparison matrix from gathered evidence: one row per "
        "product (grouped by its domain) with its extracted feature claims and any "
        "pricing hint. Run after retrieval to see who the competitors are and how they "
        "stack up. Returns Competitor rows; research sources are not treated as rivals."
    )
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        ev = as_evidence_list(args.evidence)
        groups: dict[str, list[Evidence]] = {}
        for e in ev:
            name = _competitor_name(e.url)
            if name:
                groups.setdefault(name, []).append(e)
        for seed in args.competitors:
            groups.setdefault(seed.strip().title(), [])

        rows: list[Competitor] = []
        for name, items in groups.items():
            feats: list[str] = []
            seen: set[str] = set()
            pricing: str | None = None
            url = items[0].url if items else None
            for e in items:
                text = evidence_text(e)
                if pricing is None:
                    pm = _PRICE.search(text)
                    if pm:
                        pricing = pm.group(0).strip()
                for sent in _SPLIT.split(text):
                    s = sent.strip()
                    low = s.lower()
                    if 8 <= len(s) <= 140 and any(c in low for c in _FEATURE_CUES):
                        key = low[:50]
                        if key not in seen:
                            seen.add(key)
                            feats.append(s)
                    if len(feats) >= args.max_features_each:
                        break
            rows.append(Competitor(name=name, url=url, features=feats, pricing=pricing,
                                   notes=f"{len(items)} evidence item(s)"))

        # most-evidenced competitors first, capped
        rows.sort(key=lambda c: len(c.features), reverse=True)
        rows = rows[: args.max_competitors]
        return ToolResult(ok=True, payload=rows, evidence=ev)


TOOL = BuildCompetitorMatrix()

if __name__ == "__main__":
    import json
    e = [Evidence(source="web", url="https://acme.io/pricing", title="Acme",
                  snippet="Acme supports PDF export and integrates with Slack. Pricing $29/mo."),
         Evidence(source="web", url="https://acme.io/features", title="Acme features",
                  snippet="Offers real-time analytics and a dashboard."),
         Evidence(source="github", url="https://github.com/x/y", title="ignored",
                  snippet="supports webhooks")]
    out = TOOL.run(evidence=[x.model_dump() for x in e])
    print(json.dumps(out.model_dump(), indent=2, default=str))
