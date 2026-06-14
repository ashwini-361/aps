# memory.md — APS build plan & working memory

> Single source of truth for **what we are building, in what order, and why**.
> Companion file [`decision.md`](decision.md) records every place where this plan
> was changed during implementation, with the reason.

---

## 0. What APS is (one paragraph)

**Autonomous Product Studio (APS)** turns a one-line product idea
(*"Build an AI SaaS for resume screening"*) into a structured **startup execution
package** — market research → demand validation → competitor analysis → PRD → TRD →
architecture → execution plan → pitch/investor materials. The output is **evidence,
not code**. A CEO/orchestrator routes the idea through five specialist subagents,
each in its own context, each returning a **typed Pydantic object** the orchestrator
holds (`ResearchReturn → PRD → TRD → ExecutionPlan → PitchPackage`).

The five requirements it is engineered to clear:
1. **50+ model-driven tools** — 52-tool registry; ~30 hit genuinely different live
   sources, so the model *chooses* rather than being routed by a dispatch table.
2. **Subagent orchestration** — 5 isolated specialists, typed returns.
3. **Long-horizon** — one run ≈ 25–35 tool calls; only compact summaries reach the
   model's context, structured evidence is held by the loop and compressed at the end.
4. **Production scaffolding** — LangGraph, FastAPI+SSE, Pydantic, Structlog, Tenacity,
   Prometheus, Pytest.
5. **Composition** — typed handoffs, every arrow is an object, not a re-prompt.

---

## 1. Scope of THIS work

Owner roles (from `docs/TEAM_GUIDE.md`): **P1** = orchestration/brain, **P2** =
tools+downstream agents+infra, **P3** = frontend+API.

**We implement everything EXCEPT the frontend and the orchestrator** (left untouched
on purpose, per request):

| Left untouched (NOT us) | Built by us (this pass) |
|-------------------------|--------------------------|
| `frontend/` (P3) | `src/aps/tools/analysis/*` — finish the 4 stub tools |
| `src/aps/orchestrator/*` (graph, run, events) | `src/aps/tools/{product,architecture,execution,presentation}/*` — 22 new agent tools |
| `src/aps/api/*` (P3 boundary) | `src/aps/agents/{product,architecture,execution,presentation}/agent.py` — 4 real agents |
| `src/aps/agents/research/*` (P1) | `src/aps/infra/*` — logging, retry, metrics, rate_limiter |
| `src/aps/state/models.py` (frozen contract) | `src/aps/tools/registry.py` — extend auto-discovery to new namespaces |
| `src/aps/config/settings.py` (P1) | `tests/` — full pytest suite (currently empty) |

**Frozen contract — do NOT edit:** `src/aps/state/models.py`. All our outputs are the
existing types (`PRD`, `TRD`, `ExecutionPlan`, `PitchPackage`, `Evidence`, …).

---

## 2. Ground rules discovered from the environment

- **Python 3.10** here (pyproject claims 3.11+). Code must run on 3.10 → no `Self`,
  no 3.11-only syntax. `X | Y` unions and `list[...]` are fine.
- **Only `pydantic`, `pytest`, `requests` are installed.** `langgraph`, `langchain`,
  `structlog`, `tenacity`, `prometheus_client` are **absent**. Therefore everything we
  write must **import cleanly without those packages** — infra guards its optional
  imports and degrades to a no-op/std fallback; downstream agents and tools depend
  only on `pydantic` + stdlib (+ guarded `requests`). This keeps the whole suite
  green here while staying production-real when the deps are installed.
- **Tools never let raw payloads into the model's context** — they return compact
  `ToolResult(evidence=[...], payload=...)`; the agent/loop holds structure.
- **Tools are deterministic verbs; artifact *writing* is the agent's reasoning**
  (ADR-0004). No `generate_prd`-style LLM wrapper tools.

---

## 3. The 52-tool registry (target)

| Namespace | Count | Status before | Action |
|-----------|-------|---------------|--------|
| retrieval | 20 | real | leave as-is |
| analysis | 10 | 6 real, 4 stub | **finish 4 stubs** |
| product | 6 | none | **create** |
| architecture | 6 | none | **create** (real OpenAPI) |
| execution | 6 | none | **create** |
| presentation | 4 | none | **create** |
| **total** | **52** | | registry auto-discovers all 6 namespaces |

Stubs to finish (analysis): `build_competitor_matrix`, `estimate_market_size`,
`rank_opportunities`, `detect_trend_signal`.

New agent tools:
- **product:** `generate_personas`, `generate_user_stories`, `prioritize_features`,
  `define_mvp_scope`, `acceptance_criteria`, `assemble_prd`
- **architecture:** `design_data_model`, `design_api_contract` (OpenAPI 3.0),
  `choose_tech_stack`, `estimate_scale`, `design_architecture`, `assemble_trd`
- **execution:** `plan_repo_structure`, `generate_backlog`, `plan_sprints`,
  `estimate_effort`, `generate_roadmap`, `estimate_infra_cost`
- **presentation:** `generate_pitch_outline`, `generate_demo_script`,
  `generate_investor_memo`, `generate_judge_brief`

> Infra (`logging`, `retry`, `metrics`, `rate_limiter`) is **NOT counted as tools** —
> it's platform capability (the deliberate Req-1 judgment call).

---

## 4. Composition chain we are completing (Req 5)

```
idea
 └─ Research (P1, exists) ──► ResearchReturn{market_size, competitors[], pain_points[], evidence[]}
       └─ Product (us)     ──► PRD{personas[], features[], mvp_scope, requirements[], sources[]}
             └─ Architecture (us) ──► TRD{data_model, api_spec(OpenAPI), stack[], scale_estimate}
                   └─ Execution (us) ──► ExecutionPlan{repo_plan, backlog[], sprints[], roadmap, infra_cost}
                         └─ Presentation (us) ──► PitchPackage{pitch_outline, demo_script, investor_memo}
```

Each downstream agent: pulls its **registry-scoped** tools via `tools_for(namespace)`
(proves ADR-0005 per-agent scoping), runs them as a deterministic pipeline over the
**real upstream typed object**, and returns the next typed object. Deterministic (not
an LLM loop) by design — see decision.md D2.

---

## 5. Step-by-step build order

1. **memory.md** (this file) + task list. ✅ contracts understood, nothing frozen touched.
2. **Infra** (foundation, used everywhere):
   - `logging.py` → `configure_logging()` (structlog JSON if present, else stdlib).
   - `retry.py` → `with_retry(fn)` (tenacity exp backoff ×3 if present, else simple loop).
   - `metrics.py` → counters + `setup_metrics(app)` (prometheus if present, else no-op).
   - `rate_limiter.py` → per-source token bucket (`acquire(source)`), monotonic clock.
3. **Analysis tools** — implement the 4 stubs deterministically, matching `_text.py`
   helpers and the `extract_*`/`cluster_themes` style.
4. **Agent tools** — 4 new packages under `src/aps/tools/`, each module exposes
   `TOOL = ...` so the registry auto-discovers it. `design_api_contract` emits a
   **valid OpenAPI 3.0** dict. Update `registry.py` to scan the 6 namespaces.
5. **Downstream agents** — Product → Architecture → Execution → Presentation, each a
   scoped deterministic pipeline returning its typed object.
6. **Tests** — see §6. Add `[tool.pytest.ini_options] pythonpath=["src"]` so `import
   aps` works without `pip install -e`.
7. **decision.md** — finalize the deviations log.
8. **Commit** — clean incremental commits on `main`, author **abhay-codes07**
   <abhaysingh0293@gmail.com>, **no Claude co-author**. Push deferred (collaborator on
   ashwini-361/aps or fork — decided later).

---

## 6. Test plan (Definition of Done)

- **Registry:** discovers exactly **52** tools across 6 namespaces; every tool has a
  non-empty model-grade `description` and a typed `args_schema`; no tool name collides.
- **Retrieval tools:** with no API keys + `allow_fixture_fallback=True`, each returns a
  well-formed `ToolResult` (fixture path) — never raises, never makes a live call in CI.
- **Analysis tools:** deterministic outputs on crafted evidence (pains found, matrix
  shape, market-size string, ranked opportunities, trend direction).
- **Agent tools:** persona/feature/OpenAPI/backlog shapes; `design_api_contract`
  output validates as OpenAPI 3.0 (has `openapi`, `info`, `paths`).
- **Agents:** each returns its exact Pydantic type from a real upstream object; no
  field is empty when upstream has data; idea propagates through the chain.
- **Composition:** end-to-end `stub_research → Product → Architecture → Execution →
  Presentation` runs offline and every artifact is schema-valid and non-trivial.
- **Infra:** importable & functional with the optional deps **absent** (degraded) and,
  if installed, with them present.
- **Command:** `python -m pytest tests/ -q` is green on this machine (py3.10, no LLM keys).

---

## 7. Status ledger

- [x] memory.md
- [x] infra (4) — logging, retry, metrics, rate_limiter (all dependency-guarded)
- [x] analysis stubs (4) — build_competitor_matrix, estimate_market_size, rank_opportunities, detect_trend_signal
- [x] agent tools (22) + registry — registry now discovers **52** tools across 6 namespaces
- [x] downstream agents (4) — Product, Architecture, Execution, Presentation (deterministic, scoped)
- [x] tests — **120 passed**; `ruff` clean in scope; full offline composition chain covered
- [x] decision.md final — deviations D1–D8 recorded
- [x] commits on main as abhay-codes07 (PR #1 merged)

### Follow-up round 2 (post-merge, still excluding frontend + orchestration)
- [x] **Infra wired into the tool layer** — `infra/http.py` (per-host rate limit +
  Tenacity retry + logging) now backs every retrieval tool's live call; `BaseTool.run()`
  meters + logs every one of the 52 tools centrally.
- [x] **Eval scorers** — `tests/evals/scorers.py` E1/E3/E4/E6 implemented (deterministic);
  the orchestrator-driven runner in `run_eval.py` stays a P1 TODO (orchestration).
- [x] **CI** — `.github/workflows/ci.yml` runs scoped ruff + full pytest.
- Suite now **131 passing** (added http-wiring, live-path, scorer, and metering tests).

### Follow-up round 3 (orchestration — now in scope; only the React `frontend/` excluded)
- [x] **Real LangGraph orchestrator** (`orchestrator/graph.py`) wires all five agents
  Idea→Research→Product→Architecture→Execution→Presentation; each node emits lifecycle
  events and degrades gracefully (Research → fixture when no LLM key/dep) so a run always
  reaches `run_complete`. Verified running on real `langgraph` 1.2.
- [x] **EventBus** reworked (`orchestrator/events.py`): sync publish + per-run history +
  replay for late subscribers.
- [x] **Research agent loop fixed** — it now actually *executes* the model's requested
  tools and collects real Evidence (was a no-op that appended fake "ok").
- [x] **Eval runner** (`tests/evals/run_eval.py`) drives the graph over the gold set and
  scores it with `scorers.py`; writes `report.md`. Runs offline (stub research) and live.
- [x] **FastAPI backend** (`api/main.py`) wired: POST /runs (background run), GET status,
  SSE events from the bus, artifact endpoints, `/metrics` mounted. (React `frontend/` and
  the `api/mock.py` replay server are the only things left untouched.)
- Suite now **142 passing**; whole `src`+`tests` tree is `ruff`-clean; CI runs the real
  stack (LangGraph + FastAPI). See decision.md D12–D15.

### Follow-up round 4 (plan.md — renderer, PRD depth, eval, tool hardening, Gemini)
Implementing **all of `docs/plan.md` (W1–W6)** on top of the merged `main` (which already
has fan-out research, keyless path, honest degradation, artifact store — 150 tests). Full
production framing in `docs/PRODUCTION_PLAN.md`. Workstreams:
- **W1 — Renderer layer** (`src/aps/render/`): typed artifact → Markdown, on-demand,
  **pure / total / deterministic / graceful**, **infra-not-a-tool** (never in the registry,
  never counted in the 52). `base.py` helpers + research/prd/trd/execution/pitch + registry.
- **W2 — Gemini tool-calling**: harden the default model path (bind_tools/schema), smoke
  assertion + skipped live test; live numbers need a key (documented).
- **W3 — Thin-PRD fix**: a **feature floor** that promotes real lower-signal pains/competitor
  features (never fabricates) so the PRD isn't a 1-feature doc when richer signal exists.
- **W4 — Tool hardening**: `pytrends` optional extra; Reddit OAuth path; every fixture
  fallback logs loudly; README **key → env-var → unlocks** table.
- **W5 — Broaden eval**: `prd_feature_count ≥ 3` regression scorer; eval across ≥4 gold
  ideas; aggregate numbers in MEMO/EVALUATION.
- **W6 — Wire renderer**: `GET …/artifacts/{name}?format=md` → `text/markdown` (a
  `contract:` change); JSON path unchanged; `demo_run.py` drops rendered docs beside JSON.
- **Invariant:** JSON stays the source of truth & the only thing persisted; `state/models.py`
  frozen; renderer is infra. Don't break the existing 150 tests.

**Round 4 status — all of plan.md W1–W6 DONE (201 passing, +1 skipped live):**
- [x] W1 renderer layer (`src/aps/render/`, 20 tests) — infra, not a tool
- [x] W2 Gemini-safe binding (retrieval-only) + schema guard + key-gated live test
- [x] W3 feature floor (promotes real competitor signal, never fabricates)
- [x] W4 loud fixture fallback + `pytrends` extra + README key→capability table
- [x] W5 E11 feature-floor regression scorer + eval report column
- [x] W6 `?format=md` API endpoint (JSON path unchanged) + demo md drop
- Decisions this round: decision.md **D16–D20**. Whole `src`+`tests` `ruff`-clean.

### Round 5 (remaining.md Tier 1 → "winning product" layer; frontend still excluded)
Plan + percentages in [`remaining.md`](remaining.md). Engine ~90% done; winning-product
~45%. Implementing the **backend-only, high-demo-impact** items first (no React dependency),
one cohesive PR each, sequentially merged:
- [x] **Startup Score** (T1.4) — grade the idea 0–10 across 5 evidence-grounded dimensions
  (Market Opportunity · Competitive Whitespace · Technical Feasibility · Monetization ·
  Founder Velocity) + overall + verdict. A **derived** artifact (like the renderer): NOT a
  registry tool (52 count stays honest), NOT in the frozen `StudioState`. Computed on-demand
  from the run's stored research/PRD; exposed at `GET /runs/{id}/score[?format=md]`; rendered
  to a scorecard; printed by `demo_run.py`. ← *this PR*
- [x] Architecture-diagram Mermaid renderer (T2.2) — TRD → system flowchart + ER diagram;
  `GET /runs/{id}/artifacts/trd?format=mermaid`; demo drops `trd.mermaid.md`. ← *this PR*
- [x] Autonomous Debate / Risk agent (T2.3) — `src/aps/debate/`: a skeptic builds the case
  AGAINST; `run_debate` weighs it vs the build case + Startup Score → Build/Pivot/Don't
  verdict. `GET /runs/{id}/debate[?format=md]`; demo prints the verdict. ← *this PR*
- [x] GitHub Launch Mode (T2.4) — `src/aps/launch/`: **real** GitHub REST API creates a repo
  + README + milestones + issues from the execution package; no-token → safe preview (no
  network). `POST /runs/{id}/launch/github`; `scripts/live_github_launch_smoke.py` for the
  real run. ← *this PR*
- [x] Explain-Why (T2.5) — `src/aps/explain/`: per PRD feature, the pain/competitor it came
  from + grounding evidence + a confidence score. `GET /runs/{id}/explain[?format=md]`; demo
  prints avg confidence. ← *this PR* · **all backend differentiators in remaining.md done**;
  the rest (live timeline, evidence graph, replay) are frontend (excluded).
- **Invariant kept:** JSON-native pipeline, frozen `state/models.py`, 52-tool count, 201 tests.

### Round 9 (close the backend↔frontend gap for the three "action" features)
Audit found the demo-defining action features were implemented in the backend but never
exposed on `/v1`, so the React UI could not reach them. Wired all three end-to-end (decision
[`D32`](decision.md)), keeping the non-invasive hydration pattern (seed mock → real on success):
- [x] **Explain-Why** → `GET /v1/runs/{id}/explain` (`mappers.explain`) + a new **"Explain
  Why"** dashboard panel (per-feature provenance, inspired-by, 0–100 confidence bars).
- [x] **GitHub Launch Mode** → `POST /v1/runs/{id}/launch` (`engine.launch_github`, preview by
  default / real repo with a PAT) + a **"Launch Mode"** dashboard panel (Preview button →
  repo/milestone/issue summary). 404s until the run has a PRD.
- [x] **Architecture diagrams** → `GET /v1/artifacts/trd/content?format=mermaid`
  (`mappers.artifact_mermaid`) + a `MermaidDiagram` component rendering the TRD's flowchart +
  ER **as live diagrams** on the Artifacts page (mermaid dep, dynamically code-split). TRD seed
  flipped `building → complete` so the renderer is reachable.
- Client: `api.explain` / `api.launch` / `api.artifactMermaid` added to `frontend/src/lib/api.ts`.
- **Verified:** 381 pass / 1 skip, ruff clean, `npm run build` ok.

### Round 10 (surface the multi-provider failover chain — decision [`D33`](decision.md))
Audit of the System page found its "fallback chain" + "Provider Access" panels hardcoded to
fictional providers (Claude→GPT-4o→Gemini), while the real `multipleAPIplan` failover layer was
never on `/v1`. Closed it:
- [x] **`GET /v1/system/providers`** (`mappers.system_providers`) — real resolved failover chain,
  per-provider live key availability + circuit-breaker open/closed, full registry (rpm/tools/
  signup). Falls back to `DEFAULT_CHAIN` (`configured:false`) so it's never empty.
- [x] System page "fallback chain" → real primary + fallbacks (availability dots, ⚡ on open
  breaker); "Provider Access" → real registry providers (active/standby/open). `api.systemProviders()`.
- **Verified:** 382 pass / 1 skip, ruff clean, `npm run build` ok. Remaining `/v1` mock endpoints
  (dna, timeline, system memory/kg/quality/cost/observability/heatmap) are genuinely cosmetic —
  no real backing exists (per [`D31`](decision.md)); `api.timeline` isn't even consumed by the UI.

### Round 11 (deeper backend hardening — adversarial quality pass, decision [`D34`](decision.md))
Stress-tested the three quality-critical heuristics; found + fixed 4 real defects:
- [x] **Startup Score rewarded absence of evidence** — empty/degraded brief scored ~7/10
  "Promising". Whitespace no longer maxes without competitor data, Velocity neutral without a
  PRD, and a grounding gate caps degraded (≤4.5) / thin (≤5.5) overalls. Stub demo: 7.0 → **4.5**.
- [x] **Pain: bare URL → pain** (`…/broken-links-guide`) and **space-separated nav bar → pain**
  (`Home Products Pricing About Login broken`). Now reject URL-dominated / <2-prose-word / nav-bar
  segments. Short real complaints + demand signals preserved.
- [x] **Competitor: IP host → competitor "1"** (`192.168.1.1`). Reject IP/localhost/numeric labels.
- **Verified:** +14 adversarial tests, full suite **396 pass / 1 skip**, ruff clean.

### Round 12 (feature-title hardening — decision [`D35`](decision.md))
Probed `pain_to_feature_title` (pain → PRD feature title → TRD entities/API paths); fixed degenerate output:
- [x] Pronoun-subject complaints → feature titled **"It"/"I"** (e.g. "It is unusable" → "It"). Now
  strip pronoun leads; map subject-less complaints to a capability **theme** (broken→"Reliability &
  stability", slow→"Performance & speed", etc.).
- [x] **Demand pains name the wanted capability**: "no way to bulk delete" → "Bulk delete";
  "looking for a privacy-first habit tracker" → "Privacy-first habit tracker".
- [x] Strip trailing prepositions ("Export my data ~~to~~"), route ALL-CAPS shouts to the theme,
  never emit empty/pronoun (worst case "Core capability"). Clean noun phrases untouched.
- **Verified:** +5 tests, full suite **401 pass / 1 skip**, ruff clean.

### Round 13 (data-model entity hardening — decision [`D36`](decision.md))
`design_data_model` mints entities from idea/features → these become OpenAPI schemas + API paths.
Probing exposed adjectives/adverbs/gerunds as DB entities ("personal finance" → `Personal`,
"realtime multiplayer chess" → `Realtime`/`Multiplayer`, "managing posts" → `Managing`):
- [x] Extended `_STOP_ENTITY` with ~70 adjectives + pure-verb gerunds.
- [x] Added `_is_modifier` morphological guard: `-ly` adverbs + `-ized/-izing` participles dropped,
  with a small `-ly` noun allowlist (family, supply, …) so real nouns survive.
- [x] Nominal `-ing` entities preserved (Planning/Screening/Ranking/Voting); head nouns win
  (Finance, Tracker, Couple, Chess, Media, Post). Demo TRD: `User, Finance, Tracker, Couple`.
- **Verified:** +4 tests, full suite **405 pass / 1 skip**, ruff clean.

### Round 14 (user-story + tech-stack hardening — decision [`D37`](decision.md))
- [x] **User stories** quoted the raw pain ("I want to overcome 'no way to bulk delete'"). Now name
  the capability via `pain_to_feature_title` ("I want bulk delete") + dedupe shared capabilities.
- [x] **Tech-stack cues** matched as substrings → "ai" fired on blockch**ai**n/em**ai**l/tr**ai**ning,
  "ml" on ht**ml** → spurious "ML serving". Switched to leading word-boundary match (`\b<cue>`);
  prefix/stem matching preserved (stream→streaming, notif→notification).
- **Verified:** +6 tests, full suite **411 pass / 1 skip**, ruff clean.

### Round 15 (persona goals + presentation-layer audit — decision [`D38`](decision.md))
- [x] **Persona goals** pasted raw pain ("Resolve: It is unusable"). Now the positive inverse
  capability via `pain_to_feature_title` ("Reliability & stability"); frustrations keep raw pains.
  Completes the raw-pain-leak sweep (features→D35, user stories→D37, personas→here).
- Investor memo + pitch outline verified **data-driven** (use real market/competitors/scope/cost,
  degrade to generic only when empty) — no change. MVP scope handles empty/Could-only — no change.
- **Verified:** +1 test, full suite **412 pass / 1 skip**, ruff clean.

### Round 16 (surface the 5 Launch Studio artifacts in UI — decision [`D43`](decision.md))
The merged Launch Studio (Brand/Legal/Funding/Availability/Compliance) produced 5 artifacts that were
backend-only (renderable but not in the `/v1` catalog or frontend navigator). Wired end-to-end:
- [x] Added all 5 to `mappers.ARTIFACTS` (+ agent labels); `artifacts_list` filters by the graph's own
  enable-gates so disabled branches (compliance off / availability under pytest) aren't phantom cards.
- [x] Frontend Artifacts navigator hydrates from `api.runArtifacts` (real list, mock seed offline);
  new `MarkdownArtifact` renders real backend markdown for non-bespoke artifacts; ```svg → real logo.
- **Verified on a fresh LIVE run:** 9 artifacts surfaced (5 core + brand/legal/funding/availability),
  all render real markdown, compliance correctly absent. +2 tests, 535 pass / 1 skip, build ok.

### Round 17 (audit fixes: brand naming + pain noise 2nd pass + positioning — decision [`D44`](decision.md))
Read-only audit of the Launch Studio agents found 3 quality bugs; fixed all (nothing else touched):
- [x] **Pain extraction (2nd pass):** added solicitation-question, marketing/article-title, Title-Case
  headline, positive-idiom, and extra-pitch ("was born out of") filters. ~10/15 garbage → real pains.
- [x] **Brand naming:** `derive_name` skips adjectives/verbs/generic words + a trademark denylist, fixes
  the article-only fallback, singularizes → SubscriptionTracker / DogWalking / Studio (no Unwanted/Uber/AnApp).
- [x] **Positioning truncation:** `clean_core` 8→12 words + trailing trim → no mid-phrase cut.
- [x] Polish: `pain_to_feature_title` strips a leading conjunction.
- **Verified:** +6 tests, full suite **541 pass / 1 skip**, ruff clean, frontend build ok.

### Round 18 (proper fix: backend verifies Firebase ID tokens — decision [`D45`](decision.md))
Frontend Firebase auth (PRs #51/#52) sent Firebase ID tokens the `/v1` API couldn't validate → Start
(authedPost) 401'd with no retry → "won't initialize a run". Fixed: `firebase_auth.py` verifies Firebase
tokens via google-auth (project-id audience, no service account); `current_user` + WS accept demo JWT OR
Firebase token; gated on `APS_FIREBASE_PROJECT_ID` (hermetic when unset). Verified live: `POST /v1/runs`
→ 201 for a Firebase user. +6 tests, 547 pass / 1 skip, ruff clean, build ok.

### Round 19 (OpenAI-first reliability — decision [`D46`](decision.md))
With a paid OpenAI key as chain primary, three things could still fail a run; fixed all:
- [x] UI model pin was a hard lock (single provider, no failover) → picking exhausted Gemini killed the
  run. Now a pin = the PREFERRED head of the failover chain (still fails over). `settings.get_chat_model`.
- [x] `/v1/models` defaulted to gemini/nim and only offered those → now defaults to the chain PRIMARY
  (OpenAI) and offers every chained provider.
- [x] Research diversified onto exhausted free providers → `APS_RESEARCH_DIVERSIFY=false` makes all
  sub-researchers start from the chain head (OpenAI) + failover.
- **Verified live:** full run on OpenAI only (0 gemini 429s, 0 thrash), completed score 5.9. +3 tests,
  549 pass / 1 skip, ruff clean.

### Round 20 (research relevance gate + fragment cleanup — decision [`D47`](decision.md))
A reviewer scored a run 2.5/10: off-topic pains ("YouTube AdBlock", "Gmail addon" for a "Private
Activity Tracker") and broken features ("However about a week", "Maintainer]"). Diagnosis corrected
— the query layer is intent-aware already; the gap was NO relevance check anywhere.
- [x] New deterministic tool `tools/analysis/score_evidence_relevance.py` — scores each evidence
  0–1 by idea-noun-stem overlap (`_text.tokenize` + `_inflect.singularize`), tags `Evidence.relevance`.
- [x] `_compress` gates the **pain-extraction input** to the relevant subset (competitor/market keep
  the full set — they have a denylist / TAM floor, and a real competitor can be on-topic with
  different words, e.g. "SAST scanning" vs "security review", so a global lexical drop would wrongly
  remove it). Floor guard: nothing on-topic → top-K for pains + `degraded`/`low_relevance`.
- [x] Hybrid: optional LLM refinement `research/_relevance.py` rescues borderline items, gated on
  `APS_ENABLE_RELEVANCE_LLM` + key + not-pytest (hermetic). Backstop is always deterministic.
- [x] ODR prompt port: `_SYSTEM` now tells the model to write specific intent-bearing queries and
  keep only on-topic results; keyless path builds a focused query from the idea stems.
- [x] Fragment cleanup `_text.py`: extended `_CONJ_LEAD` (however/when/…), clause-skip for orphaned
  subordinate leads, relative-clause cut ("API that gives me" → "API"), stray-bracket strip.
- [x] Contract (additive, approved — first edit to `state/models.py` since round 19):
  `Evidence.relevance`, `ResearchReturn.evidence_relevance`. Flags `APS_ENABLE_RELEVANCE_GATE`
  (default on; off = byte-identical), `APS_RELEVANCE_MIN=0.15`, `APS_ENABLE_RELEVANCE_LLM` (off).
- Registry 68→69. **+12 tests** (relevance scorer/gate, fragment fixes, off-topic-pain integration);
  full suite **561 pass / 1 skip**, hermetic/offline. Not committed (user handles git).

### Round 21 (intent-based query planning — decision [`D48`](decision.md))
Phase 1 "fix the source" (companion to Round 20's relevance gate which fixed the downstream): make
retrieval ask on-topic questions so off-topic material is never pulled.
- [x] New `plan_queries(idea)` in `supervisor.py` — one cheap LLM call → N=6 idea-anchored search
  phrases (ODR local-deep-researcher `query_writer_instructions` adapted), deterministic
  `_fallback_queries` for no-key/pytest/keyless.
- [x] Sharpened `plan_subtopics`: `_PLAN_SYSTEM` rewritten (ODR `lead_researcher_prompt` /
  `research_lead_agent.md` scoping) + `_fallback_subtopics(idea,k)` interpolates the idea core so the
  no-key/pytest path delegates SHARP sub-questions, not generic category labels.
- [x] Seeding (one planning call per path): `gather_evidence(seed_queries=…)` appends phrases to the
  task; single-unit `run_research` seeds via `plan_queries` (lazy import — agent↔supervisor cycle);
  keyless asks each no-key tool the top-3 planned phrases instead of one token-query.
- [x] Flag `APS_ENABLE_QUERY_PLANNING` (default on; off = byte-identical) + `APS_QUERY_PLAN_COUNT=6`.
- **+8 tests** (hermetic fallback paths) → **569 pass / 1 skip**, ruff clean. Live (NIM) verified:
  sub-questions + phrases sharp/idea-anchored. Branch `feat/research-query-planning` stacked on
  `feat/research-relevance-gate`. Not committed at log time (user handles git / PR).

### Round 22 (relevance judge + pain validation + entity allow-list — decision [`D49`](decision.md))
Quality hardening after Round 20 (gate) + 21 (query planning); feature-synthesis split to a follow-up.
- [x] Phase 3a: folded the user's `relevance_gate.py` into `score_evidence_relevance.py` — `_related`
  morphology matcher (private~privacy, tracker~tracking) + `_JUNK` lexicon hard-reject (Stake bonus,
  sales jobs). No duplicate tool.
- [x] Phase 3b: `research/_relevance.py` `refine`→`judge` — LLM keeps-only-relevant (ODR compress
  prompt), DISCARDS lexical false-positives + rescues borderline; `_compress` calls it; gated
  (`APS_ENABLE_RELEVANCE_LLM` + key + not-pytest) so hermetic; empty verdict → deterministic fallback.
- [x] Phase 4a: `extract_pain_points._PRODUCT_DESC` bars "X is a <…> tool/app/platform" blurbs
  ("ZeroTrace is a powerful … tool") unless a real complaint follows.
- [x] Phase 4c: `design_data_model._STOP_ENTITY` += continuation conjunctions → fixes /howevers.
- **+9 tests → 578 pass / 1 skip**, ruff clean. Live NIM: judge kept ActivityWatch, dropped CMS/GLAST
  particle-"tracker" papers. Branch `feat/research-quality-hardening` stacked on
  `feat/research-query-planning`. Follow-up PR: Phase 4b feature synthesis (cluster pains→themes).

### Round 23 (feature synthesis — decision [`D50`](decision.md))
The split-out follow-up to Round 22. `prioritize_features` now SYNTHESIZES instead of pasting
one-feature-per-pain: `synthesize_pain_features` clusters pains by their clean-title token-set,
subset-merges specific→general ("Export quickly"→"Export"), and emits one feature per theme
(priority = MAX severity in the cluster, description aggregates the pains). Clustering is on the
synthesized TITLE token-set (not raw keywords) so distinct pains like "pain 0/1/2" stay distinct and
the W3 floor still holds; table-stakes/floor/max/sort + the single-pain description format are
unchanged. Chose this over reusing `cluster_themes` (keyword clustering merges "pain 0/1/2" → 1,
breaking the no-competitor floor test). +6 tests → **584 pass / 1 skip**, ruff clean. Branch
`feat/feature-synthesis` stacked on `feat/research-quality-hardening`. Completes the advisor's
Phase 3+4 (relevance compression + pain validation + feature synthesis + entity allow-list).

### Round 24 (relevance eval — decision [`D51`](decision.md))
Phase 5: lock D47–D50 with eval metrics so they can't silently regress. Three scorers in
`tests/evals/scorers.py` (E12 evidence_relevance_rate >=0.8, E13 off_topic_rejection_rate ==1.0 from
`fixtures/offtopic.json`, E14 feature_titles_clean), wired into `run_eval.py` report columns + hard-
asserted by hermetic `tests/unit/test_relevance_eval.py`. E14 caught a real bug: the stub's "[stub]
…" pain yielded title "Stub] users report friction" → fixed `_text.clean_label` to strip a leading
"[label]" prefix (Maintainer]/normal titles unchanged). +6 tests → **590 pass / 1 skip**, ruff clean.
Live NIM (g07): relevance_rate **0.871 (>=0.8 met)**, titles clean, floor met, e2e+prd_valid. Branch
`feat/relevance-eval` off latest `main` (carries merged D47–D50). All four prior PRs (#61 + 3 more) merged.
