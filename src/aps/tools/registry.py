"""aps.tools.registry — auto-discovers tools so adding one never edits a shared list.

Scans tools/retrieval/ and tools/analysis/ (and agent tool modules) for objects that
satisfy the Tool protocol, indexed by namespace. Agents request tools by namespace
(ADR-0005: per-agent scoping, <=20 visible).
"""
from __future__ import annotations
import importlib
import pkgutil
from aps.tools.base import ToolImpl


def _discover(package_name: str) -> list[ToolImpl]:
    found: list[ToolImpl] = []
    pkg = importlib.import_module(package_name)
    for mod in pkgutil.iter_modules(pkg.__path__):
        if mod.name.startswith("_"):
            continue
        m = importlib.import_module(f"{package_name}.{mod.name}")
        tool = getattr(m, "TOOL", None)          # each module exposes TOOL = MyTool()
        if isinstance(tool, ToolImpl):
            found.append(tool)
    return found


def load_registry() -> dict[str, list[ToolImpl]]:
    """Return {namespace: [tools]}. Called once at startup."""
    registry: dict[str, list[ToolImpl]] = {}
    for pkg in ("aps.tools.retrieval", "aps.tools.analysis"):
        for tool in _discover(pkg):
            registry.setdefault(tool.namespace, []).append(tool)
    # product/architecture/execution/presentation tools live with their agents;
    # those agents register their own tools similarly. (P2 wires this.)
    return registry


def tools_for(namespace: str) -> list[ToolImpl]:
    return load_registry().get(namespace, [])
