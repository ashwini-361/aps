"""
aps.agents.research.agent — Research Agent.

EXTRACTED from Open Deep Research, not forked. The control-flow shape (bind tools →
model emits calls → execute → feed back → loop → compress) is ODR's; the code,
types, and tools are yours. ~70 lines you fully own and can defend in a review.

Flow:  PLAN (system prompt frames the task)
       → TOOL LOOP (model ↔ scoped retrieval+analysis tools, capped)
       → COMPRESSION (dedupe_and_rank_evidence + validate_with_sources)
       → typed ResearchReturn

The loop never lets raw tool output pile up in the model's context — the model gets
compact text summaries; structured Evidence is held by the loop and compressed at the
end. That separation IS the Req-3 long-horizon context strategy.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from aps.config.settings import get_chat_model, get_settings
from aps.state.models import Evidence, ResearchReturn
from aps.tools.registry import tools_for
from aps.tools.binding import bind, drain_results

_SYSTEM = """You are a market-research agent for a startup studio.
Given a product idea, investigate it using the tools available. Find:
- real user pain points (GitHub issues, HN, Reddit, Stack Exchange),
- competitors and their features/pricing,
- signals of market size and demand.
Call tools to gather REAL evidence. Prefer specific sources over generic web search
when you can name a repo, subreddit, or package. Stop when you have enough grounded
evidence to characterize the market. Do not write a report — just gather."""


def run_research(idea: str) -> ResearchReturn:
    s = get_settings()
    tools = tools_for("retrieval") + tools_for("analysis")  # scoped to THIS agent (<=30)
    model = get_chat_model()
    bound, lc_by_name = bind(model, tools)

    messages = [SystemMessage(_SYSTEM), HumanMessage(f"Product idea: {idea}")]
    collected: list[Evidence] = []

    for _ in range(s.max_tool_calls_per_agent):           # recursion cap (TRD C2)
        ai = bound.invoke(messages)
        messages.append(ai)
        calls = getattr(ai, "tool_calls", None)
        if not calls:                                     # model is done gathering
            break
        for call in calls:                                # actually EXECUTE each tool
            tool = lc_by_name.get(call.get("name"))
            if tool is None:
                content = f"[error] unknown tool {call.get('name')}"
            else:
                try:
                    # invoking the wrapped tool runs the real tool and captures its
                    # structured ToolResult out-of-band (binding._LAST_RESULTS); the
                    # model only sees the compact text we return here (Req-3 discipline).
                    content = tool.invoke(call.get("args", {}))
                except Exception as e:
                    content = f"[error] {call.get('name')}: {e}"
            messages.append(ToolMessage(content=content, tool_call_id=call["id"]))
        for _name, result in drain_results():             # pull structured Evidence
            if result.ok:
                collected.extend(result.evidence)

    return _compress(idea, collected)


def _compress(idea: str, evidence: list[Evidence]) -> ResearchReturn:
    """COMPRESSION node — your replacement for ODR's report writer + dedup.

    Calls your own analysis tools so the logic stays in tools, not buried here.
    """
    from aps.tools.analysis import dedupe_and_rank_evidence as dd
    from aps.tools.analysis import validate_with_sources as vs
    from aps.tools.analysis import extract_pain_points as pp
    from aps.tools.analysis import estimate_market_size as ms
    from aps.tools.analysis import build_competitor_matrix as cm

    ranked = dd.TOOL.run(evidence=[e.model_dump() for e in evidence]).payload or evidence
    valid = vs.TOOL.run(evidence=ranked).payload or ranked
    pains = pp.TOOL.run(evidence=valid).payload or []
    size = ms.TOOL.run(evidence=valid).payload or ""
    comps = cm.TOOL.run(evidence=valid).payload or []

    # tolerate stubbed analysis tools during early build: fall back to raw evidence
    return ResearchReturn(
        idea=idea,
        market_size=size if isinstance(size, str) else "",
        competitors=comps if isinstance(comps, list) else [],
        pain_points=pains if isinstance(pains, list) else [],
        evidence=valid if isinstance(valid, list) and valid and isinstance(valid[0], Evidence) else evidence,
    )
