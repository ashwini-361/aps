"""aps.orchestrator.graph — CEO/orchestrator (P1).

A LangGraph StateGraph over StudioState. Holds ONLY typed agent returns (Req 3).
Routes Idea -> Research -> Product -> (Architecture -> Execution -> Presentation).
Publishes lifecycle Events to the bus the API streams over SSE.

Day 1: route to STUB agents that return fixture objects so typed state flows end to
end before any tool is real (TEAM_GUIDE §6). Then swap stubs for real agents.
"""
from __future__ import annotations
from aps.state.models import StudioState
from aps.orchestrator.events import EventBus


def build_graph(bus: EventBus):
    """Return a compiled LangGraph app. P1 implements.

    Nodes: research -> product -> architecture -> execution -> presentation.
    Edges are linear in v1 (the orchestrator may later branch/fan-out via Send).
    Each node: emit agent_start, run the agent, store its typed return, emit agent_end.
    """
    # from langgraph.graph import StateGraph, START, END
    # g = StateGraph(StudioState)
    # g.add_node("research", make_research_node(bus))
    # ... add_edge(START,"research"); add_edge("research","product"); ...
    # return g.compile()
    raise NotImplementedError("P1: build the LangGraph StateGraph")


def run_sync(idea: str, bus: EventBus) -> StudioState:
    """Convenience entry used by the API and CLI."""
    raise NotImplementedError("P1: invoke build_graph(bus) on StudioState(idea=idea)")
