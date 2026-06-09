"""aps.tools.base — the Tool contract every P2 tool implements.

A tool is a fine-grained REAL operation (ADR-0004). Retrieval tools hit a live
source and return normalized Evidence; analysis tools operate on retrieved data.
Artifact *writing* is the agent's job, never a tool.
"""
from __future__ import annotations
from typing import Protocol, runtime_checkable
from pydantic import BaseModel
from aps.state.models import ToolResult


class Tool(Protocol):
    name: str                       # snake_case; what the model emits
    namespace: str                  # retrieval | analysis | product | architecture | execution | presentation
    description: str                # the model reads THIS to choose — write it well
    args_schema: type[BaseModel]    # typed inputs

    def run(self, **kwargs) -> ToolResult: ...


@runtime_checkable
class ToolImpl(Protocol):
    name: str
    namespace: str
    description: str
    args_schema: type[BaseModel]
    def run(self, **kwargs) -> ToolResult: ...


class BaseTool:
    """Optional convenience base. Set the four class attrs; implement _run()."""
    name: str = ""
    namespace: str = ""
    description: str = ""
    args_schema: type[BaseModel]

    def run(self, **kwargs) -> ToolResult:
        try:
            args = self.args_schema(**kwargs)
        except Exception as e:  # bad args -> typed error, not a crash
            return ToolResult(ok=False, error=f"bad_args: {e}")
        return self._run(args)

    def _run(self, args: BaseModel) -> ToolResult:  # P2 implements per tool
        raise NotImplementedError


# --------------------------------------------------------------------------- #
# Shared helpers (used by every concrete tool)
# --------------------------------------------------------------------------- #
USER_AGENT = "autonomous-product-studio/0.1 (research agent; +https://github.com)"
DEFAULT_TIMEOUT = 15


def fixture_or_error(msg: str, evidence=None, payload=None) -> ToolResult:
    """Demo resilience (TRD §7): if fixture fallback is allowed, return recorded
    sample data so a judge can always run the tool; otherwise surface a typed error.

    `evidence` is a list[Evidence] to hand back when no key / no network / bad dep.
    """
    from aps.config.settings import get_settings

    if get_settings().allow_fixture_fallback:
        return ToolResult(ok=True, payload=payload, evidence=list(evidence or []))
    return ToolResult(ok=False, error=msg)
