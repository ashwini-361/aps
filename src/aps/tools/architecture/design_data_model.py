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

_STOP_ENTITY = {"solve", "table", "stakes", "support", "feature", "core", "reliable"}


def _entity_name(title: str) -> str | None:
    toks = [t for t in tokenize(title) if t not in _STOP_ENTITY and len(t) > 3]
    if not toks:
        return None
    return toks[0].capitalize()


class Args(BaseModel):
    features: list[Feature] = Field(default_factory=list)
    personas: list[Persona] = Field(default_factory=list)
    max_entities: int = Field(8, ge=1, le=20)


class DesignDataModel(BaseTool):
    name = "design_data_model"
    namespace = "architecture"
    description = (
        "Design the data model (entities and fields) from the PRD's features and "
        "personas. Seeds a User entity and one entity per feature, with default fields. "
        "Use first in TRD assembly — the API contract is generated from this."
    )
    args_schema = Args

    def _run(self, args: Args) -> ToolResult:
        entities: dict[str, dict] = {
            "User": {"fields": {"id": "uuid", "email": "string", "role": "string",
                                 "created_at": "datetime"}}
        }
        seen = {"user"}
        for f in args.features:
            name = _entity_name(f.title)
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            entities[name] = {"fields": {
                "id": "uuid", "owner_id": "uuid", "name": "string",
                "status": "string", "created_at": "datetime", "updated_at": "datetime",
            }}
            if len(entities) >= args.max_entities:
                break
        return ToolResult(ok=True, payload={"entities": entities})


TOOL = DesignDataModel()

if __name__ == "__main__":
    import json
    out = TOOL.run(features=[Feature(title="Resume parsing engine", description="x", priority="Must").model_dump()])
    print(json.dumps(out.model_dump(), indent=2, default=str))
