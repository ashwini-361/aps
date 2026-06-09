"""
aps.orchestrator.graph — CEO/orchestrator.

EXTRACTED from ODR's supervisor pattern: a graph node routes to a subagent and
collects its TYPED return. v1 is linear (Research → Product → ...), not fan-out —
fan-out via Send is a later optimization, not needed for the vertical.

The orchestrator holds ONLY structured returns in StudioState (Req-3 context
strategy). It emits lifecycle Events to the bus the API streams over SSE.

USE_STUBS lets the whole graph run end-to-end on Day 1 with fixture agents, so the
API and frontend work before the real loop/tools land (TEAM_GUIDE §6).
"""
from __future__ import annotations

import os
from langgraph.graph import StateGraph, START, END

from aps.state.models import StudioState, RunStatus, Event
from aps.orchestrator.events import EventBus

USE_STUBS = os.getenv("APS_USE_STUBS", "false").lower() == "true"


def _research_node(bus: EventBus, run_id: str):
    def node(state: StudioState) -> dict:
        _emit(bus, run_id, "agent_start", {"agent": "research"})
        if USE_STUBS:
            from aps.agents.research.stub import stub_research
            research = stub_research(state.idea)
        else:
            from aps.agents.research.agent import run_research
            research = run_research(state.idea)
        _emit(bus, run_id, "artifact_ready", {"name": "research"})
        _emit(bus, run_id, "agent_end", {"agent": "research"})
        return {"research": research, "current_agent": "product"}
    return node


def _product_node(bus: EventBus, run_id: str):
    def node(state: StudioState) -> dict:
        _emit(bus, run_id, "agent_start", {"agent": "product"})
        from aps.agents.product.agent import run_product
        try:
            prd = run_product(state.research)
        except NotImplementedError:
            from aps.agents.product.stub import stub_prd     # see note below
            prd = stub_prd(state.research)
        _emit(bus, run_id, "artifact_ready", {"name": "prd"})
        _emit(bus, run_id, "agent_end", {"agent": "product"})
        return {"prd": prd, "current_agent": None}
    return node


def build_graph(bus: EventBus, run_id: str):
    g = StateGraph(StudioState)
    g.add_node("research", _research_node(bus, run_id))
    g.add_node("product", _product_node(bus, run_id))
    g.add_edge(START, "research")
    g.add_edge("research", "product")
    g.add_edge("product", END)
    # v1 stops at PRD (the deep vertical). Add architecture/execution/presentation
    # edges here when those agents are real — one line each.
    return g.compile()


def run_sync(idea: str, bus: EventBus, run_id: str = "run_cli") -> StudioState:
    app = build_graph(bus, run_id)
    state = StudioState(idea=idea, status=RunStatus.RUNNING)
    out = app.invoke(state)
    final = StudioState(**out) if isinstance(out, dict) else out
    final.status = RunStatus.COMPLETE
    _emit(bus, run_id, "run_complete", {"status": "complete"})
    return final


def _emit(bus: EventBus, run_id: str, type_: str, data: dict) -> None:
    import asyncio
    ev = Event(type=type_, data=data)
    try:
        loop = asyncio.get_event_loop()
        loop.create_task(bus.publish(run_id, ev))
    except RuntimeError:
        pass  # sync/CLI context with no loop — events still recorded in state if wired
