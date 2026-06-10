# Autonomous Product Studio (APS)

An autonomous multi-agent organization that turns a one-line idea into a startup
execution package: market research → demand validation → competitor analysis →
PRD → TRD → architecture → execution plan → pitch/demo/investor materials.

The output is **not code**. It is a structured, evidence-grounded execution package.

```
"Build an AI SaaS for resume screening"
        │
        ▼
  CEO / Orchestrator
        │
  ┌─────┴────────────────────────────────────────────┐
  ▼         ▼            ▼            ▼            ▼
Research → Product → Architecture → Execution → Presentation
(20 retrieval   (PRD)      (TRD,        (backlog,    (pitch,
 + 10 analysis             OpenAPI)     roadmap)     memo)
 tools)
```

---

## Why this design

- **Req 1 (50+ model - driven tools):** 52 tools, of which ~30 (retrieval + analysis)
  touch genuinely different live sources, so the model *chooses* rather than being
  routed by a hand-written dispatch table. Each agent only ever sees its ~10–20
  scoped tools, so selection stays coherent. Infra (logging, retry, metrics) is
  **not** counted as tools.
- **Req 2 (subagent orchestration):** five specialist subagents, each in its own
  context, each returning a typed Pydantic result the orchestrator holds.
- **Req 3 (long-horizon):** a single run is naturally 25–35 tool calls.
- **Req 4 (production scaffolding):** LangGraph, FastAPI, Pydantic, Structlog,
  Tenacity, Prometheus, Pytest.
- **Req 5 (composition):** typed handoffs — `Research.pain_points → Product.assemble_prd
  → prd.requirements → Architecture → Execution`.

---

## Repo map

| Path | Owner | What lives here |
|------|-------|-----------------|
| `docs/` | All | PRD, TRD, HLD, ADRs, Evaluation Plan, API contract, wireframes |
| `src/aps/state/` | **P1** (Orchestration) | Typed Pydantic state — **the contract everyone codes against** |
| `src/aps/orchestrator/` | **P1** | CEO graph, routing, fan-out, typed state assembly |
| `src/aps/agents/research/` | **P1** | Research Agent (forked from ODR loop) |
| `src/aps/config/` | **P1** | Model/provider/limit config |
| `src/aps/tools/retrieval/` | **P2** (Agent Code) | 20 real retrieval tools |
| `src/aps/tools/analysis/` | **P2** | 10 analysis tools |
| `src/aps/agents/product/` | **P2** | Product Agent + tools |
| `src/aps/agents/architecture/` | **P2** | Architecture Agent + tools |
| `src/aps/agents/execution/` | **P2** | Execution Agent + tools |
| `src/aps/agents/presentation/` | **P2** | Presentation Agent + tools |
| `src/aps/infra/` | **P2** | logging, retry, metrics, rate limiter |
| `src/aps/api/` | **P3** (Frontend) backend boundary | FastAPI app, SSE/WebSocket streaming |
| `frontend/` | **P3** | React UI: run console, live pipeline, artifact viewer |
| `tests/` | All | unit + eval harness |

See **[docs/TEAM_GUIDE.md](docs/TEAM_GUIDE.md)** for the full three-person workflow.

---

## Quickstart

```bash
# 1. Python env
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # or: pip install -r requirements.txt

# 2. Keys (free tiers — see docs/TRD.md §Free-tier mapping)
cp .env.example .env             # fill GEMINI_API_KEY, GITHUB_PAT, TAVILY_API_KEY, ...
# Provider switch: APS_MODEL_PROVIDER=gemini|nim. The cheap agentic dev default on NIM is
# nvidia/nvidia-nemotron-nano-9b-v2 — the no-key retrieval tools (HN/arXiv/Wikipedia/PyPI/
# npm/StackExchange/jobs) return real data with only an LLM key set.

# 3. Run the core vertical from the CLI
python -m aps.orchestrator.run "Build an AI SaaS for resume screening"
python scripts/run_research.py "Build an AI SaaS for resume screening"   # research only, typed brief
python scripts/live_research_smoke.py "..."   # assert the live loop selects >=2 real tools

# 4. Run the API (Person 3 develops against this)
uvicorn aps.api.main:app --reload

# 5. Frontend
cd frontend && npm install && npm run dev
```

---

## Build order (depth over breadth)

1. **Vertical 1 (build completely):** Idea → Research → Validation → PRD.
   This is the Req-1 proof *and* the part a reviewer interrogates.
2. Then, thin but real: Architecture (real OpenAPI out) → Execution → Presentation.
3. Be honest in `docs/MEMO.md`: what's deep, what's stubbed, and why.

> One finished vertical beats ten agents at 40%.

**Status (2026-06-10):** full pipeline wired (52 tools, all 6 agents), **150 tests green**
(offline/hermetic). The live research tool-loop is validated against a real model (NIM
nemotron); research **fan-out** (parallel sub-researchers → one merged brief, behind
`APS_RESEARCH_FANOUT`) is live. Production scaffolding done (LLM rate-limit, file artifact
store). **Honest run states:** valid key → real LLM research (`complete`); **no key → a
deterministic keyless path** runs the no-key tools directly and still returns real grounded
evidence (`complete`); invalid key → fail fast (`failed`); only a total miss → labeled stub
(`degraded`) — a fixture-backed run is never reported `complete`. Eval scored live on g01:
e2e, schema-valid PRD, coverage 1.0. Coherent demo run committed at `docs/demo_state.json`.
