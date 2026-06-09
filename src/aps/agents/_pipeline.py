"""Shared helpers for the deterministic downstream agents (P2).

The downstream agents (Product/Architecture/Execution/Presentation) are deterministic
tool *pipelines*, not LLM tool-loops — see decision.md D2. They still honor per-agent
tool scoping (ADR-0005): each agent pulls only `tools_for(namespace)` from the registry
and dispatches by tool name through `call()`, which also records metrics.

Leading underscore → the registry/tooling never mistakes this for a tool module.
"""
from __future__ import annotations

from aps.tools.registry import tools_for
from aps.state.models import ToolResult
from aps.infra.metrics import record_tool_call


def scoped(namespace: str) -> dict[str, object]:
    """Return {tool_name: tool} for exactly the tools this agent is allowed to see."""
    return {t.name: t for t in tools_for(namespace)}


def call(tools: dict[str, object], name: str, **kwargs):
    """Run a scoped tool by name, record the call, and return its payload.

    Raises KeyError if the agent reaches for a tool outside its scope (a real guardrail),
    and ValueError if the tool reports failure — surfacing problems instead of emitting a
    silently-broken artifact.
    """
    tool = tools[name]  # KeyError = out-of-scope tool, intentionally loud
    result: ToolResult = tool.run(**kwargs)
    record_tool_call(name, getattr(tool, "namespace", "?"), result.ok)
    if not result.ok:
        raise ValueError(f"tool {name} failed: {result.error}")
    return result.payload
