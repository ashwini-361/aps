"""design_data_model — derive entities/fields from the PRD's features and personas.

Deterministic: always seed a User entity (from personas), then mint one entity per
feature's salient noun, each with sensible default fields (id, timestamps, a couple of
domain fields). Returns {entities: {Name: {fields: {field: type}}}}. No LLM, no network.
"""
from __future__ import annotations


from pydantic import BaseModel, Field

from aps.tools.base import BaseTool
from aps.state.models import ToolResult, Feature, Persona
from aps.tools.analysis._text import tokenize

# Tokens that must never become a database entity. Feature titles are often raw pain/issue
# text ("Solve: this is a great app...", "Inconvenient, annoying..."), so the leading token
# is frequently a VERB or ADJECTIVE, not a domain noun. We filter those out and take the
# first remaining noun-like token; if none survives we return None and the caller pads with a
# generic entity rather than minting a verb/adjective entity (e.g. `Rejects`, `Great`).
_STOP_ENTITY = {
    # filler / framing
    "solve", "feature", "request", "core", "table", "stakes", "with", "that", "from",
    "this", "your", "their", "into", "more", "than", "when", "what", "which", "where",
    "please", "describe", "description", "related", "problem", "also", "currently", "just",
    "plain", "thing", "things", "stuff", "able", "unable", "need", "needs", "want", "wants",
    # verbs (pain/feature phrasing)
    "reject", "rejects", "rejected", "screen", "screens", "build", "builds", "create",
    "creates", "manage", "manages", "track", "tracks", "enable", "enables", "improve",
    "improves", "optimize", "optimizes", "generate", "generates", "provide", "provides",
    "handle", "handles", "reduce", "reduces", "automate", "automates", "integrate",
    "integrates", "detect", "detects", "analyze", "analyzes", "find", "finds", "make",
    "makes", "allow", "allows", "ensure", "ensures", "deliver", "delivers", "support",
    "supports", "update", "updates", "share", "shares", "store", "stores", "save", "saves",
    "help", "helps", "keep", "keeps", "show", "shows", "view", "views", "send", "sends",
    "resolve", "resolves", "fix", "fixes", "edit", "edits", "remove", "removes", "delete",
    "deletes", "cancel", "cancels", "submit", "submits", "solved", "solving",
    # adjectives / adverbs (the common leakers)
    "great", "awesome", "amazing", "awful", "terrible", "good", "best", "better", "worse",
    "worst", "easy", "simple", "hard", "difficult", "fast", "slow", "quick", "modern",
    "legacy", "secure", "private", "public", "smart", "automatic", "automated", "manual",
    "seamless", "intuitive", "powerful", "flexible", "scalable", "reliable", "robust",
    "custom", "free", "premium", "basic", "advanced", "real", "live", "instant",
    "convenient", "inconvenient", "frustrating", "annoying", "bothersome", "broken",
    "missing", "limited", "lacking", "native", "mobile", "online", "offline", "local",
    "cloud", "open", "full", "partial", "high", "many", "some", "very", "really", "super",
    "extremely", "qualified", "valid", "existing", "poor", "time",
}


def _singularize(noun: str) -> str:
    """Best-effort singular so REST pluralization stays sane (Teams -> Team -> /teams)."""
    low = noun.lower()
    if low.endswith("ies") and len(noun) > 4:
        return noun[:-3] + "y"
    if low.endswith(("ses", "xes", "zes", "ches", "shes")) and len(noun) > 4:
        return noun[:-2]
    if low.endswith("s") and not low.endswith("ss") and len(noun) > 3:
        return noun[:-1]
    return noun


def _candidate_nouns(text: str) -> list[str]:
    """Clean, noun-like tokens from free text: alpha-only (drops hyphenated fragments like
    'privacy-first' / 'non-cons'), length >= 4, and not a known verb/adjective/filler."""
    return [t for t in tokenize(text or "")
            if len(t) >= 4 and t.isalpha() and t not in _STOP_ENTITY]


class Args(BaseModel):
    features: list[Feature] = Field(default_factory=list)
    personas: list[Persona] = Field(default_factory=list)
    idea: str = Field("", description="product idea — the primary source of clean domain nouns")
    max_entities: int = Field(8, ge=1, le=20)


class DesignDataModel(BaseTool):
    name = "design_data_model"
    namespace = "architecture"
    description = (
        "Design the data model (entities and fields) from the product idea, PRD features and "
        "personas. Seeds a User entity, then mints entities from clean DOMAIN NOUNS (the idea "
        "first — feature titles are often raw pain text). Use first in TRD assembly — the API "
        "contract is generated from this."
    )
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        entities: dict[str, dict] = {
            "User": {"fields": {"id": "uuid", "email": "string", "role": "string",
                                 "created_at": "datetime"}}
        }
        seen = {"user"}
        # Domain-noun sources in priority order: the IDEA (clean) first, then feature titles
        # (often raw/truncated pain text), then persona goals. Verbs/adjectives/fragments are
        # filtered; names are singularized so pluralization can't produce '/teamses'.
        texts = [args.idea]
        texts += [f.title for f in args.features]
        texts += [g for p in args.personas for g in (p.goals or [])]
        for text in texts:
            for noun in _candidate_nouns(text):
                name = _singularize(noun).capitalize()
                if len(name) < 4 or name.lower() in seen:
                    continue
                seen.add(name.lower())
                entities[name] = {"fields": {
                    "id": "uuid", "owner_id": "uuid", "name": "string",
                    "status": "string", "created_at": "datetime", "updated_at": "datetime",
                }}
                if len(entities) >= args.max_entities:
                    break
            if len(entities) >= args.max_entities:
                break
        # Guarantee a non-trivial model even when nothing clean was found, rather than
        # minting a verb/adjective/fragment entity to pad the count.
        if len(entities) < 2:
            entities["Record"] = {"fields": {
                "id": "uuid", "owner_id": "uuid", "title": "string",
                "created_at": "datetime", "updated_at": "datetime",
            }}
        return ToolResult(ok=True, payload={"entities": entities})


TOOL = DesignDataModel()

if __name__ == "__main__":
    import json
    out = TOOL.run(features=[Feature(title="Resume parsing engine", description="x", priority="Must").model_dump()])
    print(json.dumps(out.model_dump(), indent=2, default=str))
