# HANDOFF.md — Autonomous Product Studio, end-to-end

> Final hand-off for the work built on this project. Everything below is **implemented,
> integrated, and tested** (`347 passing, 1 skipped-live, ruff-clean`). The React `frontend/`
> (4 pages) is **shipped and wired to the backend** (`feat/frontend-backend-wiring`); remaining
> frontend polish + the backend additions it needs are spelled out for P3 in
> **[docs/WIREFRAMES.md](docs/WIREFRAMES.md)** (widget→endpoint map) and
> **[docs/API_CONTRACT.md](docs/API_CONTRACT.md)** (live-vs-planned API). This doc is the map:
> what exists, how it fits, how to run/verify it, and what a next person would pick up.

---

## 1. What APS does (in one line)

One product idea → a CEO orchestrator routes it through five specialist subagents to produce a
typed, evidence-grounded **startup execution package** (Research → PRD → TRD → Execution →
Pitch), then a reasoning/action layer **scores** it, **debates** it, **explains** every feature,
and **ships a real GitHub repo** — over a **multi-provider LLM backend** that fails over and
diversifies across providers so it never depends on one API.

---

## 2. Everything that was built (subsystem map)

### Core pipeline (the package)
| Subsystem | Path | What it is |
|---|---|---|
| Typed contract | `state/models.py` | the frozen Pydantic types every agent returns/consumes |
| CEO orchestrator | `orchestrator/` | real **LangGraph** graph, EventBus (SSE), run entrypoint |
| Research agent | `agents/research/` | LLM tool-loop · **fan-out supervisor** (parallel sub-researchers) · **keyless** path · compression |
| Downstream agents | `agents/{product,architecture,execution,presentation}/` | deterministic, registry-scoped pipelines → PRD · TRD(OpenAPI) · ExecutionPlan · PitchPackage |
| 52 tools | `tools/{retrieval,analysis,product,architecture,execution,presentation}/` | model-callable; ~30 over distinct live sources; auto-discovered registry |
| Infra | `infra/` | http(retry/rate-limit) · metrics · rate_limiter · **llm rate-limit** · artifact_store · logging |
| API | `api/` | FastAPI: runs · SSE · artifacts · `?format=md\|mermaid` · `/score` `/debate` `/explain` `/launch` · `/metrics` |

### Reasoning / action layer (beyond documents)
| Feature | Path | Endpoint |
|---|---|---|
| 🎯 Startup Score (0–10, 5 dims, grounded) | `scoring/` | `GET /runs/{id}/score[?format=md]` |
| ⚖️ Autonomous Debate (Risk agent → verdict) | `debate/` | `GET /runs/{id}/debate[?format=md]` |
| 🔍 Explain-Why (feature → evidence + confidence) | `explain/` | `GET /runs/{id}/explain[?format=md]` |
| 📊 Architecture Mermaid diagrams | `render/architecture_mmd.py` | `GET /runs/{id}/artifacts/trd?format=mermaid` |
| 🚀 GitHub Launch Mode (REAL repo+issues) | `launch/` | `POST /runs/{id}/launch/github` |
| 📝 Markdown renderers (all artifacts) | `render/` | `?format=md` |

### Multi-provider LLM backend (`config/`)
Registry of **18 cloud + 5 self-hosted** providers · **failover** chain · **per-provider rate
limits** · **parallel diversification** (each sub-researcher on a different provider) ·
**capability router** · **circuit breaker** · **quota ledger** · **portable context** · key
rotation. All opt-in behind `APS_PROVIDER_CHAIN`; the single `gemini`/`nim` path is unchanged.
Full design: [`multipleAPIplan.md`](multipleAPIplan.md).

### Artifact quality (credible output on noisy ideas)
- `extract_pain_points` — a **noise filter** extracts the real complaint sentence and rejects
  nav/CTA chrome, greetings, and issue-template scaffolding (so a navbar never becomes the
  headline feature).
- `build_competitor_matrix` — a **denylist** drops directories/social/review-aggregators
  (LinkedIn, Dev, Crozdesk, G2…) so only real products are competitors.
- `design_data_model` — idea-first domain nouns + a large stop-word list (entity quality).

---

## 3. How to run it

```bash
pip install -e ".[dev]"
cp .env.example .env                  # optional keys; runs without them (degraded), better with

# CLI — full studio on any idea
python -m aps.orchestrator.run "Build an AI SaaS for resume screening"
python scripts/demo_run.py "<idea>"   # prints score/debate/explain/launch + drops JSON+MD+Mermaid

# API (the frontend's backend) — serves /runs /models /stats /health /providers + SSE
uvicorn aps.api.main:app --reload          # http://127.0.0.1:8000

# Frontend (React/Vite) — in a second terminal; dev-proxies /runs etc. to :8000
cd frontend && npm install && npm run dev  # http://localhost:5173
#   Pipeline: enter an idea, pick a model (NVIDIA NIM free models / Gemini), Initiate →
#             live SSE pipeline + terminal → View Artifacts (PRD/TRD/Score/Debate/Explain).
#   The model dropdown is backed by GET /models; the run honors it per-run (config.model).

# Multi-provider (never rely on one API)
APS_PROVIDER_CHAIN="groq,cerebras,gemini,nim" python scripts/demo_run.py "<idea>"
# Self-hosted (offline): start LM Studio/vLLM/etc., then:
APS_PROVIDER_CHAIN=vllm,gemini APS_ENABLE_VLLM=true python scripts/demo_run.py "<idea>"
```

## 4. How to verify (what a reviewer runs)

```bash
pytest                                    # 319 passing, 1 skipped-live, offline/hermetic
ruff check src tests                      # clean
python scripts/live_research_smoke.py "<idea>"     # (key) model selects ≥2 distinct tools
python scripts/live_providers_smoke.py "<idea>"    # (keys) provider × tool-calling matrix
python scripts/live_github_launch_smoke.py "<idea>"# (PAT)  creates a real repo
```

**Honest run states:** `complete` (real/keyless evidence) · `degraded` (ran on the labeled
stub fixture — never reported as complete) · `failed` (invalid key, fail-fast). A fixture-
backed run never masquerades as real.

---

## 5. Status & what remains

**Done & integrated:** core pipeline · 52 tools · reasoning/action layer · multi-provider +
self-hosting · artifact-quality filters · eval harness · 319 tests · honest degradation.

**Frontend — now wired to the backend** (critical path complete). The React `frontend/` is no
longer a static mock: Pipeline starts runs with a per-run **model selector** and streams the
live SSE timeline/terminal; Artifacts renders the real PRD/TRD/Execution/Pitch + Score/Debate/
Explain via `?format=md|mermaid`; Dashboard/System show real `/stats /health /providers /models`.
New backend endpoints added for the UI: `GET /runs` (list), `/models`, `/stats`, `/health`,
`/providers`, and `POST /runs` now honors `config.{provider,model}` (contextvar propagated into
the fan-out). Deferred polish: evidence-graph visual, agent replay scrubber, auth/multi-user.
The data for an **Evidence Graph** is already produced by
Explain-Why + the `composition` events.

**Optional polish (non-blocking):** broaden the live eval beyond `g01`; a managed datastore
(Redis/Postgres) in place of the in-memory + file store; Docker/`/healthz`/RUNBOOK for a hosted
demo (sketched in [`docs/PRODUCTION_PLAN.md`](docs/PRODUCTION_PLAN.md)).

---

## 6. Where the decisions live

- [`memory.md`](memory.md) — the build plan and ledger across all rounds.
- [`decision.md`](decision.md) — every deviation/decision with reasons (D1–D29).
- [`docs/MEMO.md`](docs/MEMO.md) — what's deep vs thin and the defended tradeoffs (live numbers).
- [`multipleAPIplan.md`](multipleAPIplan.md) — the multi-provider design (Part 1 + Part 2).
- [`remaining.md`](remaining.md) — the "winning product" roadmap (backend items ✅; frontend ⏳).
