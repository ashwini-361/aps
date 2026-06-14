# decision.md — deviations from the plan, and why

> Companion to [`memory.md`](memory.md). Each entry is a place where the original plan
> (memory.md / the repo's docs) was changed during implementation, the **reason**, and
> **what improved**. If a decision in memory.md caused a problem, the fix is recorded here.

Scope reminder (evolved across rounds): rounds 1–2 covered tools/agents/infra; round 3
brought in the **orchestrator, API backend, and research loop**; round 4 implemented all of
`docs/plan.md` (renderer, PRD depth, eval, tool hardening, Gemini). The **only** area left
untouched is the React `frontend/` (+ its `api/mock.py` replay server). The frozen contract
`src/aps/state/models.py` stayed untouched through round 19; round 20 (D47) made the first
**additive-only** change to it (two optional/defaulted fields), approved as a contract change.

---

## D1 — Agent tools live under `src/aps/tools/<namespace>/`, not "with their agents"

**Plan said:** `docs/DESIGN.md` / TEAM_GUIDE: "product/architecture/execution/
presentation tools live with their agents," and `registry.py` only scanned
`retrieval` + `analysis`.

**Problem:** that splits tool discovery across two mechanisms (registry scan for some,
ad-hoc registration for others) and risks an agent ↔ tool circular import (the agent
imports its tools, the registry imports the agent's package).

**Decision:** put all 22 new tools in `src/aps/tools/{product,architecture,execution,
presentation}/` and extend `registry.py` with a single `TOOL_PACKAGES` tuple scanned
uniformly. Agents fetch their set via `tools_for(namespace)`.

**Why it's better:** one auto-discovery path for all 52 tools; per-agent scoping
(ADR-0005) is enforced in exactly one place; adding a tool is still just a new file
(no shared list edits — the property TEAM_GUIDE wanted); no circular imports.

---

## D2 — Downstream agents are deterministic tool-pipelines, not LLM tool-loops

**Plan said:** every agent is an LLM that selects tools via function-calling (like the
Research agent).

**Problem:** an LLM loop needs a live model key (Gemini/NIM) and `langchain`, neither
available in this environment (py3.10, only `pydantic`+`pytest`+`requests` installed).
That would make the Product/Architecture/Execution/Presentation agents **untestable and
un-runnable offline**, and a reviewer couldn't reproduce them.

**Decision:** implement the four downstream agents as **deterministic pipelines** that
still pull only their registry-scoped tools (`tools_for(namespace)`) and dispatch by
name through `agents/_pipeline.py`. The Research agent (P1, out of scope) remains the
LLM-driven, model-selects-tools proof for Req-1.

**Why it's better / consistent with the plan:** `docs/MEMO.md` already declares these
agents "thin-but-real" and "depth over breadth." Req-1 (model-driven selection over a
50-tool registry) is satisfied by the Research agent binding 30 distinct tools; the
downstream agents don't need to re-prove it. Result: 120 fast, deterministic, offline
tests and byte-reproducible artifacts. If a model key is later wired in, these pipelines
can be swapped for tool-loops without changing the typed I/O.

---

## D3 — Infra guards its optional dependencies

**Plan said:** infra uses Structlog / Tenacity / Prometheus directly.

**Problem:** `prometheus_client` isn't installed here (and in a minimal env none of the
three may be), so a hard import would break `import aps.infra.*` and the whole suite.

**Decision:** each infra module imports its dep inside a `try/except` and degrades:
logging → stdlib JSON formatter; retry → hand-rolled exponential backoff loop; metrics →
no-op metric shims; rate limiter is stdlib-only by design.

**Why it's better:** import-safe and functional in any environment, full-fidelity when
the deps are present. Infra remains **not counted as tools** (the deliberate Req-1
judgment call).

---

## D4 — `generate_judge_brief` output is folded into the investor memo

**Plan said:** Presentation has 4 tools incl. `generate_judge_brief`, but the frozen
`PitchPackage` type has only three fields: `pitch_outline`, `demo_script`,
`investor_memo`.

**Problem:** storing a 4th artifact would require adding a field to
`state/models.py` — the **frozen Day-1 contract** shared with the API and frontend,
which we must not change.

**Decision:** keep `generate_judge_brief` as a real 4th presentation tool (needed for the
52 count and genuinely useful), but the Presentation agent appends its output to
`investor_memo` (under a `--- ` separator) instead of adding a field.

**Why it's better:** preserves the frozen contract (no break for P3), keeps all four
tools meaningful, and the judge brief is still in the package.

---

## D5 — `run_execution(trd, prd=None)` gained an optional `prd`

**Plan said:** the chain is `TRD → Execution`, i.e. `run_execution(trd)`.

**Problem:** a TRD alone has no feature list or idea string, so the backlog would be
built only from API paths — thinner than it should be.

**Decision:** add an **optional** `prd` parameter. With it, the backlog is grounded in
the real PRD features; without it, the agent falls back to API-path + baseline tasks.

**Why it's better:** richer, evidence-grounded backlog while keeping the documented
`run_execution(trd)` signature backward-compatible for whenever the orchestrator (P1)
wires this node.

---

## D6 — Tests run via `pythonpath=src`, not `pip install -e`

**Plan said:** quickstart installs the package editable.

**Problem:** `pip install -e` resolves `langgraph`/`langchain`/`fastapi`/… — heavy and
liable to fail offline — just to run unit tests that don't need them.

**Decision:** add `[tool.pytest.ini_options] pythonpath=["src"]` so `import aps` works
straight from the tree.

**Why it's better:** the suite runs with only `pydantic`+`pytest` present; no network,
no LLM stack.

---

## D7 — Lint fixed only within our ownership domain

**Context:** the repo already had ~26 `ruff` E401/F401 errors before this work.

**Decision:** auto-fixed the safe ones in **P2-owned** files (`src/aps/tools/**`,
including the pre-existing retrieval tools and `binding.py`, plus `tests/`). Left
`src/aps/orchestrator/**` and `src/aps/api/**` untouched (P1/P3 + the explicit "leave
frontend & orchestrator" instruction).

**Consequence to know:** `ruff check src` still reports a handful of pre-existing errors
in `orchestrator/run.py` and `api/mock.py`. Those are **not introduced by us** and sit in
out-of-scope files. `ruff check src/aps/tools src/aps/infra src/aps/agents tests` is
clean, and `pytest` is fully green (120 passed).

---

## D8 — Targeting Python 3.10 (pyproject declares 3.11+)

**Observation:** the runtime here is Python 3.10.11, but `pyproject.toml` says
`requires-python = ">=3.11"`.

**Decision:** all new code stays 3.10-compatible (PEP 604 `X | Y` unions and builtin
generics are fine on 3.10; avoided 3.11-only features). Did **not** edit `pyproject` to
relax the floor (that's a project-policy call for the owners).

**Why:** keeps the suite running on the actual interpreter without changing a declared
project constraint we don't own.

---

## D9 — CI lint is scoped to our directories

**Context:** the repo already had lint debt in `orchestrator/` and `api/` (P1/P3).

**Decision:** `.github/workflows/ci.yml` runs `ruff check src/aps/tools src/aps/infra
src/aps/agents tests` (the clean, in-scope dirs) + full `pytest`, rather than a repo-wide
`ruff` that would fail on pre-existing out-of-scope errors.

**Why it's better:** CI is green and meaningful for this stream's code now; when P1/P3
clear their lint, the scope can be widened to `ruff check .` in one line.

---

## D10 — Eval scorers implemented; the runner stays a P1 TODO

**Decision:** implemented the four deterministic scorers in `tests/evals/scorers.py`
(selection validity, source diversity, evidence coverage, PRD schema validity) and
unit-tested them against real artifacts. Left `run_eval.py`'s "for each gold item → run
orchestrator → score" loop as its existing `TODO(P1)`.

**Why:** the scorers are pure functions (no orchestrator) and are independently useful +
testable now; wiring them to a live run is orchestration, which is out of scope.

---

## D11 — Infra wired centrally, not per-tool

**Decision:** rather than editing resilience/observability into 52 tools, metering +
logging live once in `BaseTool.run()`, and retry + rate-limiting live in `infra/http.py`,
which the retrieval tools call instead of `requests` directly (a near drop-in swap).

**Why it's better:** one place to change observability; one place for network resilience;
the retrieval tools' call sites barely changed (lower risk on untested live paths). The
comment in those tools ("transient handled by Tenacity wrapper in infra") is now true.

---

## D12 — Orchestrator uses real LangGraph with per-node graceful degradation

**Context:** round 3 brought orchestration into scope. `langgraph`/`langchain-core`/
`fastapi` were installable in this environment, so the orchestrator is the **real
LangGraph graph** (not a fallback), exercised in tests.

**Decision:** every node is wrapped so a subagent failure degrades instead of crashing —
**Research falls back to the fixture brief** when there's no LLM key/dep (here:
`langchain-google-genai` isn't installed), downstream failures emit an `error` event and
continue. A run always reaches `run_complete`.

**Why it's better:** the full pipeline runs end-to-end **offline** (deterministic
downstream agents are always real; only Research needs a key), while remaining
production-real when keys/providers are present.

---

## D13 — API backend wired; only the React frontend is excluded

**Decision:** `api/main.py` is now wired to the orchestrator (POST /runs runs in a
background thread, GET status, SSE events by polling the bus history — thread-safe across
the worker thread and loop, artifact endpoints, `/metrics` mounted). Left untouched:
`frontend/` (React) and `api/mock.py` (the frontend's offline replay server).

**Why:** "the frontend thing" excluded by the request is the React app; the FastAPI
surface is the orchestrator's own HTTP boundary (backend), so wiring it is orchestration
work. SSE streams by **polling `bus.history()`** rather than cross-thread `asyncio.Queue`
puts, which keeps it correct without a thread-safe queue dance.

---

## D14 — Research tool loop fixed (it never executed tools)

**Problem:** the original loop appended a literal `ToolMessage("ok")` per requested call
and drained `_LAST_RESULTS`, but nothing ever *ran* the tools, so `collected` stayed
empty — research produced no real evidence even with a working model.

**Decision:** the loop now looks each requested tool up in the bound LangChain tool map
and **invokes it**, which runs the real tool, captures its structured `ToolResult`
out-of-band, and returns only a compact summary to the model (Req-3 discipline).

---

## D15 — CI now installs the real stack and lints the whole tree

**Decision:** with orchestration in scope and all pre-existing lint cleared, CI installs
LangGraph + langchain-core + FastAPI + httpx (still **no LLM provider/key** — Research
degrades offline) and runs `ruff check src tests` over the **entire** tree (now clean),
plus the full `pytest` (142 tests).

---

## D16 — TRD OpenAPI renders as a JSON fence, not YAML

**Plan said (W1):** render the OpenAPI spec in a fenced ```yaml block.

**Decision:** render it in a fenced ```json block (`json.dumps(..., sort_keys=True)`).

**Why:** YAML would add a `pyyaml` dependency for zero correctness gain; JSON is
dependency-free and deterministic. The human-friendly **endpoint summary table**
(method · path · summary) above the fence is what a reviewer actually reads; the fence is
the full machine spec. Swappable to YAML later if a consumer needs it.

## D17 — `?format=md` added without changing the JSON artifact response

**Context (W6):** `docs/API_CONTRACT.md` documents both `?format=md` **and** a
`{name, schema, body}` JSON wrapper — but the shipped endpoint (and `test_api.py`) return
the **raw** typed body.

**Decision:** add only the `?format=md` branch; leave the default JSON response exactly as
it is (raw body). The contract's wrapper is **not** retrofitted.

**Why:** retrofitting the wrapper would break the existing API test and any current
consumer ("don't break the other things"). `?format=md` is purely additive. Reconciling
the JSON wrapper is a separate `contract:` change for whoever owns the frontend.

## D18 — Feature floor promotes real signal, never fabricates (W3)

**Decision:** `prioritize_features` lifts a thin PRD toward `min_features` (3) only by
promoting **single-competitor capabilities already present in the evidence**; if no such
signal exists, the PRD stays honestly short (1–2 features) and the eval records it.

**Why:** the depth story must be *real*. A floor that invented filler features would be
exactly the dishonesty the MEMO warns against. E11 (`prd_feature_count`) reports the
floor per gold idea so regressions surface without faking success.

## D19 — Research binds retrieval-only to the model (W2)

**Decision:** `gather_evidence` binds **only the retrieval tools** to the model; the
analysis tools run deterministically in `_compress`.

**Why:** analysis tools take `list[Evidence]` (a nested schema with `$defs`) which Gemini's
strict function-calling can reject — and the model was never meant to call them (it gathers;
compression analyzes). Binding retrieval-only removes the Gemini risk, sharpens selection,
and matches how the smoke scripts already frame it ("distinct **retrieval** tools" selected,
"analysis tools fired (compress)"). Guarded by an offline schema-compat test so it can't
regress. NIM behavior is unaffected (the model already collected evidence via retrieval).

## D20 — Live provider validation is key-gated, not run in CI (W2/W5)

**Decision:** the Gemini/NIM live checks are `@pytest.mark.live` (skipped without a key) and
the multi-idea live eval is a documented manual step; CI runs the offline guards (schema
compatibility, the hermetic fake-model loop, the deterministic 8-idea eval).

**Why:** CI must stay hermetic and keyless. A judge with a key reproduces the live numbers
via `pytest -m live` / the smoke scripts; the offline guards keep the path from regressing
in the meantime.

---

## D21 — Startup Score is a *derived* artifact, not a tool and not in the frozen state

**Context (remaining.md T1.4):** the score grades an idea 0–10 across five dimensions.

**Decisions:**
1. **Not a registry tool.** It lives in `src/aps/scoring/` and is computed on demand (like
   the renderer), so the **52-tool count stays honest** — it's a derived view, not a 53rd
   model-callable tool.
2. **Not in `StudioState`.** `state/models.py` is frozen, so `StartupScore`/`Dimension` are
   defined in the scoring module and computed at request time from the run's stored
   research/PRD (`GET /runs/{id}/score`), never persisted into the typed state.
3. **Dimensions renamed so "higher is always better."** The raw analysis labels
   "Competition" and "Technical Difficulty" are ambiguous (is a high number good or bad?).
   Renamed to **Competitive Whitespace** (more room ⇒ higher) and **Technical Feasibility**
   (easier to build ⇒ higher) so the overall average is meaningful and a reader never has to
   wonder which direction is good.

**Why it's better:** demo-valuable scorecard with zero damage to the frozen contract or the
Req-1 tool count; every dimension carries a rationale (the seed for Explain-Why, T2.5).

## D22 — Architecture diagrams: Mermaid-in-Markdown, TRD-only, another derived view

**Context (remaining.md T2.2):** turn the TRD into visual diagrams.

**Decisions:**
- `render/architecture_mmd.py` emits a **Markdown doc with two ```mermaid fences** (a system
  flowchart from components/data-flow + an ER diagram from entities). Markdown-with-fences
  renders natively on GitHub **and** a frontend can lift the raw blocks for mermaid.js — one
  artifact serves both.
- Exposed as `?format=mermaid` **only on the `trd` artifact** (the others have no diagrammable
  structure); a non-TRD mermaid request is a clean 404.
- Like the renderer and the score, it's a **derived view** — pure, deterministic, not a
  registry tool, not stored, computed on demand.

**Why:** maximum demo payoff (a real architecture picture) with zero pipeline/contract change.

## D23 — Autonomous Debate is deterministic and derived (not an LLM, not stored)

**Context (remaining.md T2.3):** a Risk agent argues against building; a synthesizer issues a
Build/Pivot/Don't verdict.

**Decisions:**
- **Deterministic, not an LLM loop** — consistent with the downstream agents (D2): the risk
  flags and verdict are transparent rules over the real research/PRD + Startup Score, so the
  opinion is reproducible and defensible (no nondeterministic model take a judge can't re-run).
- **Derived, on-demand** (like the score, D21): lives in `src/aps/debate/`, exposed at
  `GET /runs/{id}/debate[?format=md]`, never a registry tool and never stored in `StudioState`.
- Verdict thresholds combine **Startup Score** (favorability) and **Risk Score** (severity-
  weighted flags) so the two features reinforce each other in the demo.

**Why:** delivers the "multi-agent reasoning, not a pipeline" moment with zero contract/tool-
count impact, and stays reproducible. (Streaming the debate as a live timeline agent is a
follow-up once the frontend lands.)

## D24 — GitHub Launch is a REAL action, preview-by-default, not a tool

**Context (remaining.md T2.4):** the tangible "✓ GitHub Repository Generated" moment.

**Decisions:**
1. **Genuinely real infrastructure** (per the explicit instruction): `launch_github` makes
   live GitHub REST API calls (`POST /user/repos`, `PUT contents/README.md`, `POST
   /milestones`, `POST /issues`) via `infra.http` (retry + rate-limit). With a `repo`-scoped
   PAT it **actually creates** the repo, README, milestones and issues and returns live URLs.
   Mocking exists **only in tests**; the production path is real (verified end-to-end via
   `scripts/live_github_launch_smoke.py`).
2. **Preview-by-default safety.** No token (or `dry_run=true`) → a clearly-labeled preview
   that makes **zero** network calls — so a demo/CI never creates a repo by accident. The
   demo prints the preview; the real action is an explicit `POST /runs/{id}/launch/github`.
3. **Plan vs action split.** `build_launch_plan` is pure/deterministic (repo name, README,
   issues, milestones); `launch_github` is the side-effecting half — so the plan is unit-
   testable offline and the action is isolated.
4. **An action, not a research tool** → not in the registry, not counted in the 52, not in
   `StudioState` (consistent with score/debate, D21/D23).

**Why:** delivers the un-fakeable "it took a real action" wow factor while staying safe to
run keyless and honest about the 52-tool count.

## D25 — Explain-Why reuses the citation primitive; derived, deterministic

**Context (remaining.md T2.5):** make the studio's reasoning visible and trustworthy.

**Decisions:**
- For each PRD feature, provenance is reconstructed **deterministically** from two real
  signals: the feature title encoded by `prioritize_features` ("Solve:" → a pain;
  "Table stakes:"/"Differentiator:" → a competitor) and **token-overlap matching** against
  the gathered evidence (the same grounding primitive the PRD renderer uses). No LLM — a
  judge can re-run and get the same "why".
- Confidence is a transparent function of evidence matches + competitor inspiration + Must
  priority — explainable, not a black box.
- Derived/on-demand like score/debate: `src/aps/explain/`, `GET /runs/{id}/explain[?format=md]`,
  not a registry tool, not stored.

**Why:** delivers the "Explain why" trust moment from real data, and seeds the Evidence
Graph (T2.1, frontend) — which is the same source→pain→requirement traceability surfaced
visually. With this, **every backend differentiator in remaining.md is done**; the remainder
(live timeline, evidence graph, replay) is frontend, which stays out of scope.

## D26 — Multi-provider failover is opt-in via `APS_PROVIDER_CHAIN`

**Context (multipleAPIplan P1–P2):** add a provider registry + a `FailoverChatModel` that
tries providers in order, failing over on 429/5xx/timeout/auth, so the system never depends
on one API.

**Decision:** gate the new behavior on **`APS_PROVIDER_CHAIN`**. When set, `get_chat_model`/
`has_llm_key`/`describe_runtime` use the resolved chain + failover model; when **unset**, the
existing single gemini/nim path runs **byte-for-byte unchanged**.

**Why it's better:** zero risk to the current behavior and the teammate provider-resolution
tests (none set the var) — multi-provider is a clean, additive opt-in. Failover classifies
**only** transport/quota/auth errors (and a missing provider package) as retryable; a real
content/validation error raises immediately so bugs aren't masked by trying every provider.
The registry is pure data (keys from env, with `*_API_KEY_2` rotation), so enabling a provider
is just setting a key.

## D27 — Parallel provider diversification + per-unit `prefer` (no double-throttle)

**Context (multipleAPIplan P10):** make one run use several providers' free quotas at once.

**Decisions:**
- The research fan-out assigns each sub-researcher a **different** provider, round-robin over
  the chain (`unit_providers(n)` — deterministic). N units → N providers' RPM in parallel →
  ~N× throughput, and any unit's 429 is covered by *its own* failover chain.
- A per-unit `prefer` moves that provider to the **head** of the FailoverChatModel's chain
  (primary), keeping the others as backups — so diversification and resilience compose.
- **No double-throttle:** in chain mode the FailoverChatModel throttles each provider's bucket
  itself, so `gather_evidence` skips the generic `acquire_llm("llm")` it still uses on the
  single-provider path. One throttle per call, on the right per-provider bucket.
- Diversification only engages when `APS_PROVIDER_CHAIN` is set with ≥2 available providers;
  otherwise every unit uses the default model (back-compat, single-provider unchanged).

**Why:** directly delivers "one run does more / save quota" — three free tiers behave as one
fast, resilient pool — while staying deterministic and fully offline-testable.

## D28 — Artifact-quality: competitor denylist for directories/social (not data-model)

**Context:** a contributor's quality review found noisy outputs on noisy ideas — polluted PRD
features (Ashwini owns that, via an `extract_pain_points` noise filter), entity over-splitting,
and **directories/social sites flagged as competitors** (Dev, LinkedIn, Crozdesk, Automateed).

**Decision (deliberately scoped to avoid collision):**
- I took **only the competitor fix**: expanded `build_competitor_matrix._DENY_NAMES` to cover
  social/community/content platforms, review/listing/aggregator sites, and news/category words,
  so listing/discussion domains stop masquerading as rivals while real products (Zeropath,
  Greptile, Latio) still surface.
- I **did not** touch `design_data_model` (entity over-splitting): it's a teammate's heavily-
  tuned file (idea-first domain nouns + a large stop-word list, with `request` already filtered)
  AND the splitting is mostly an upstream symptom that Ashwini's pain-filter cleans — editing it
  would collide with two people's work for little marginal gain.

**Why:** closes the visible "directories shown as competitors" gap on the file I own, with no
overlap with the in-flight pain-filter or the data-model owner. Deterministic, offline-tested.

## D29 — Multi-provider polish (P5/P7/P8/P9) kept transparent + globally-resettable

**Context:** the optional efficiency layer — metrics, circuit breaker, quota ledger, router,
portable context.

**Decisions:**
- **P5 metrics / P9 ledger+breaker / P8 router / P7 portable context** are each a small, pure,
  unit-testable module; the breaker/ledger use process-wide singletons and an **injectable
  clock** (so cooldown is tested without sleeping).
- The **router is deterministic** (a transparent fit-score + quota-headroom sort, no ML/random)
  so runs and tests are reproducible — wired only to *order* the fan-out's diversification pool.
- **Portable context is defensive**: a fast no-op when there are no tool calls and it returns
  the original messages on any error, so it can never break a working loop.
- The global `CircuitBreaker` is **resettable** (`BREAKER.reset()`), and the failover tests
  reset it per-test so its cross-call state never reorders an unrelated test's chain.

**Why:** delivers real resilience (route around a dead/limited provider) + observability with
zero risk to the single-provider path and the existing suite. All opt-in behind
`APS_PROVIDER_CHAIN`.

## D30 — Pain extraction: pick the complaint sentence, reject chrome (I own this, not Ashwini)

**Context:** the contributor's review showed polluted PRD features on noisy ideas (a navbar as
the headline "Must" feature). The owner chose for me to take the `extract_pain_points` fix
(piece (a)) directly rather than wait for a parallel effort.

**Decision:** rewrote `extract_pain_points` to extract the first genuine **complaint sentence**
(cue-bearing AND not noise) instead of the snippet's leading text, with `_looks_like_noise`
rejecting: greetings ("Hi …"), conversational/issue-template openers ("Documentation Request",
"Steps to reproduce", "I noticed …" within the first ~60 chars), ≥2 jammed marketing CTAs
("Get Started", "Book a Demo"), and CamelCase page-chrome. Generic single words ("description")
are deliberately NOT denylisted (they occur in real complaints).

**Why it's better:** the real complaint *after* the chrome still becomes the pain (we extract
the right sentence, not just reject the item), so we fix the pollution without dropping signal.
Verified end-to-end by `test_noisy_idea_quality` (the contributor's exact noise → a clean PRD)
plus unit tests on the reported strings. With this + the competitor denylist (D28), the
"complete vs credible" gap the contributor flagged is closed.

## D31 — Frontend↔backend: connect the high-value mock endpoints to real data

**Context:** the merged `/v1` frontend-contract layer served several endpoints from `mockdata`
even though real run data existed. The frontend auto-hydrates from real responses (keeps mock
until the backend returns real data), so the fix is backend-side.

**Connected (mock → real):**
- **`/v1/runs/{id}/evidence-graph`** — now built from the run: real source counts, **real pain
  text** as node labels, and **real source→pain edges** from each `PainPoint.source_evidence`,
  with the requirement node labeled from the real PRD feature. (Kept the fixed 5 source-node
  ids so the layout is stable and the contract's `github` node/count test holds.)
- **`/v1/system/models`** — now the **real model catalog** (NVIDIA NIM / Gemini models) with
  **live key availability**, instead of hard-coded Claude/GPT-4o. (Capped to 4 cards, 1 primary
  = the resolved default, to honor the existing contract test.)
- **`POST /v1/runs`** — accepts `model`/`provider` and passes them to the shared engine (which
  already pins them per-run); added **`GET /v1/models`** (selector catalog) and the matching
  `api.startRun(prompt, opts)` / `api.models()` on the frontend client.

**Left deliberately mock (no real backend source — cosmetic mission-control telemetry):**
per-agent cpu/mem/latency, `dna`, `timeline` (a fixed planned-phase bar), and the System page's
memory/knowledge-graph/quality/cost/observability/heatmap panels. These are stylized dashboards
with no real data behind them; the contract fills them deterministically so the UI always
renders. Documented rather than faked-as-real.

**Why:** the genuinely-traceable, demo-defining surfaces (the Evidence Graph and the model
panel) now reflect real run data; the rest is honest decorative telemetry.

## What did NOT change (guardrails honored)

- `src/aps/state/models.py` — frozen contract, untouched through every round.
- `frontend/**` (the React app) and `src/aps/api/mock.py` (its offline replay server) —
  left as-is; this is "the frontend thing" excluded by request.
- `src/aps/config/settings.py` — P1 config, untouched.
- The 52-tool count, per-agent scoping (≤20 visible), and typed composition chain — all
  preserved exactly as the design intended.

> Rounds 1–2 left `orchestrator/`, `api/`, and `agents/research/` alone; **round 3
> brought those into scope** (full LangGraph orchestrator, wired API backend, fixed
> research loop) — only the React `frontend/` + `mock.py` remain out of scope now.

## D32 — Surface the three action features that were backend-only (Explain / Launch / Mermaid)

**Context:** an audit of root-API vs `/v1` vs the frontend client found three flagship "action,
not just documents" features that the backend already implemented but the `/v1` contract never
exposed — so the UI could not reach them:

| Feature | Backend (root API) | Was on `/v1`? | Was on frontend? |
|---|---|---|---|
| **Explain-Why** (per-feature provenance + confidence) | `/runs/{id}/explain` | ❌ | ❌ |
| **GitHub Launch Mode** (ship a real repo) | `/runs/{id}/launch/github` | ❌ | ❌ |
| **Architecture diagrams** (mermaid) | `?format=mermaid` | ❌ | ❌ |

**Wired (backend `/v1` + frontend):**
- **`GET /v1/runs/{id}/explain`** → `mappers.explain` (from `aps.explain.explain_prd`): per PRD
  feature — the pain/competitor it came from, grounding evidence, and a 0–100 confidence — plus
  an overall grounded %. Surfaced as a new **"Explain Why"** dashboard panel (auto-hydrating).
- **`POST /v1/runs/{id}/launch`** → `engine.launch_github` (from `aps.launch`): preview by
  default (`dryRun`, no token), or creates a **real repo + README + milestones + issues** with a
  PAT. Surfaced as a **"Launch Mode"** dashboard panel with a Preview button + repo/issue/
  milestone summary. 404s cleanly until the run has a PRD.
- **`GET /v1/artifacts/trd/content?format=mermaid`** → `mappers.artifact_mermaid` (from
  `aps.render.architecture_mmd`): the TRD's flowchart + ER diagram as mermaid. The Artifacts page
  now renders the **TRD as live diagrams** via a new `MermaidDiagram` component (mermaid added as
  a frontend dep, dynamically code-split so it never bloats the main bundle). The TRD artifact
  seed flipped `building → complete` so the renderer is reachable.

**Why:** these are the demo-defining "it takes real action" surfaces. Leaving them backend-only
meant judges would never see them. Each follows the established non-invasive hydration pattern
(seed mock → real data on success), and the GitHub action defaults to a safe preview.

**Tests:** 5 new `/v1` integration tests (explain shape + confidence, launch preview, launch-404
without PRD, TRD mermaid content) — full suite 381 pass / 1 skip, ruff clean, `npm run build` ok.

## D33 — Surface the multi-provider failover chain on the System page (was hardcoded mock)

**Context:** the System page's *Model Orchestration* "fallback chain" and *Security & Governance*
"Provider Access" panels were hardcoded to fictional providers (Claude Sonnet → GPT-4o → Gemini
1.5 Pro, "Anthropic/OpenAI/Google API"). Meanwhile the real `multipleAPIplan` layer
(`aps.config.providers` REGISTRY + `resolved_provider_chain()` + circuit `BREAKER`) was never
exposed on `/v1` — the root API's `/providers` only covers nim/gemini, not the full chain.

**Wired (backend `/v1` + frontend):**
- **`GET /v1/system/providers`** → `mappers.system_providers`: the **real resolved failover
  chain** (ordered), each provider's live **key availability** and **circuit-breaker open/closed**
  state, plus the full registry with `rpm`/`tools`/`signup`. Falls back to showing `DEFAULT_CHAIN`
  (flagged `configured:false`) when no chain is configured, so the panel is never empty.
- **System page** — the "fallback chain" now renders the **real primary + real fallbacks** from
  the resolved chain (live availability dots; a ⚡ when a breaker is open), and "Provider Access"
  lists the **real registry providers** with active/standby/open status. `api.systemProviders()`
  added to the client; both panels keep their seed until live data lands (`usePolled`).

**Why:** multi-provider failover is one of the project's biggest backend investments; showing
fake Claude/GPT-4o providers actively misrepresented it. Now the page reflects exactly which
providers are configured, available, and tripped — real operational truth, demo-credible.

**Tests:** +1 `/v1` test (chain is ordered, registry contains the real gemini/nim/groq, every
row has bool availability + breaker state). Full suite 382 pass / 1 skip, ruff clean, build ok.

## D34 — Deeper backend hardening: stop the quality heuristics rewarding noise / absence

An adversarial pass on the three quality-critical heuristics (Startup Score, pain extraction,
competitor matrix) found four real defects, each fixed and pinned with tests.

**1. Startup Score rewarded ABSENCE of evidence (the worst one).** An empty/degraded brief
scored **~7/10 "Promising — worth a focused MVP"**: Competitive Whitespace maxed at 10 (no
competitors *found* ≠ greenfield) and Founder Velocity sat at 9 (no features defined ≠ ships
fast). A judge typing nonsense got an encouraging verdict.
- Whitespace with **no competitor data** is now "unknown" — `4.0 + evidence*0.15` (4→7), not a
  flat 10. Genuine greenfield (lots of evidence, still no rivals) still out-ranks no-data.
- Velocity with **no PRD** is neutral `6.0` (unscoped), not a free max; a tight defined scope
  beats it.
- A **grounding gate** caps the overall: a *degraded* (stub) brief ⇒ ≤ 4.5 with verdict
  "Insufficient evidence — research degraded …"; near-empty research ⇒ ≤ 5.5 "Thin evidence …".
  The stub demo now honestly reads **4.5/10** instead of 7.0. A well-evidenced idea is untouched.

**2. Pain extraction mined a bare URL into a pain.** `https://example.com/broken-links-guide`
→ a HIGH pain `"Com/broken-links-guide"` (the sentence splitter broke the URL on its dot, so the
path fragment dodged the URL check). Now `_looks_like_noise` drops URL-dominated text and any
segment without ≥2 real prose words.

**3. Pain extraction accepted a space-separated nav bar.** `"Home Products Pricing About Login
broken"` → a HIGH pain (the old CamelCase check only caught *jammed* chrome). Now ≥3 nav-label
words in a row, or ≥4 Capitalized words with no sentence connective, is rejected as chrome.

**4. Competitor matrix mined an IP host into a competitor named "1".** `192.168.1.1` → name
`"1"`. Now IP addresses / `localhost` / purely-numeric or single-char labels are rejected.

Short genuine complaints ("it is unusable") and demand signals ("can't find an app that…") are
preserved throughout. **+14 tests** (7 scoring-grounding, URL/nav-bar pain guards, IP-host
competitor guard). Full suite **396 pass / 1 skip**, ruff clean.

## D35 — Feature-title hardening: no pronoun/fragment titles; demand pains name the capability

Probing `pain_to_feature_title` (pain sentence → PRD feature noun phrase, which cascades into TRD
entities + API paths) found degenerate outputs:
- **"It is unusable" → a feature titled "It"**; **"I can't find a good app" → "I"** — the
  complaint-cut left a bare pronoun subject as the title.
- Verb-led fragments ("Is unusable"), dangling prepositions ("Export my data **to**"), and
  ALL-CAPS shouts ("THIS APP IS USELESS" → "APP") also leaked through.

Reworked the heuristic (still deterministic, no LLM):
1. **Demand pains name the WANTED thing**, not the complaint: "no way to **bulk delete**" →
   "Bulk delete"; "looking for a **privacy-first habit tracker**" → "Privacy-first habit tracker".
2. **Pronoun-lead strip** + a **degenerate/verb-lead guard** — a bare pronoun, a <3-letter scrap,
   or a complaint-fragment ("Is broken") maps to a capability **theme** by its complaint cue
   (unusable/broken → "Reliability & stability", slow → "Performance & speed", confusing →
   "Usability & onboarding", expensive → "Pricing & value", missing → "Feature coverage").
3. **Trailing function words stripped** (no "… to"/"… my"); **all-caps shouts** routed to the
   theme; never emits "It"/"I"/"" — worst case an honest "Core capability".

Clean noun phrases are untouched: "The resume parser is broken" → "Resume parser",
"Candidate ranking is slow" → "Candidate ranking", "Integration with ATS …" preserved.
**+5 tests** (pronoun guard, demand extraction, theme mapping, no-dangling-preposition,
good-path preserved). Full suite **401 pass / 1 skip**, ruff clean.

## D36 — Data-model hardening: domain-noun entities only, never adjectives/adverbs/gerunds

`design_data_model` mines entity names from the idea/features — and these become OpenAPI schemas
+ API paths, so a junk entity pollutes the TRD. Probing real ideas exposed **adjectives, adverbs,
and pure-verb gerunds minted as database entities**:
- "a privacy-first **personal** finance tracker" → entity `Personal`
- "**realtime multiplayer** chess" → `Realtime`, `Multiplayer`
- "**quickly** delete spam… the best **damn** app" → `Quickly`, `Damn`
- "platform for **managing** … posts" → `Managing`; "**decentralized** voting" → `Decentralized`

The existing `_STOP_ENTITY` denylist is inherently incomplete. Hardened (still deterministic):
1. **Extended the denylist** with ~70 common adjectives (personal, social, realtime, multiplayer,
   digital, virtual, distributed, …) and unambiguous pure-verb gerunds (managing, building,
   using, …) that modify the real head noun.
2. **Morphological guard `_is_modifier`** for the long tail the denylist can't enumerate:
   `-ly` adverbs (quickly, daily) and `-ized/-izing` participles (decentralized, optimizing) are
   never entities — high-precision, with a small `-ly` **noun allowlist** (family, supply,
   assembly, anomaly, …) so real nouns survive.

Crucially, **nominal `-ing` entities are preserved** — Planning, Screening, Ranking, Voting,
Tracking are kept (only pure-verb gerunds are listed); and the head nouns always win (Finance,
Tracker, Couple, Chess, Media, Post, Workout, Plan). The demo TRD for the finance-tracker idea now
yields `User, Finance, Tracker, Couple` (was `…, Personal, …`). **+4 tests**. Full suite **405
pass / 1 skip**, ruff clean.

## D37 — User-story phrasing + tech-stack cue precision (two adversarial fixes)

**1. User stories quoted the raw pain instead of naming a capability.** The generator's docstring
promised "I want `<capability>`" but the code emitted `I want to overcome '<raw pain>'` — so a
themed/demand pain produced *"As a hiring manager, I want to overcome 'no way to bulk delete'"* /
*"…overcome 'Reliability & stability'"*. Now it derives the capability via the hardened
`pain_to_feature_title` → *"…I want bulk delete…"* / *"…I want candidate ranking…"*, and **dedupes**
so two pains sharing a capability don't repeat.

**2. Tech-stack cues matched as substrings → false components.** `"ai" in blob` fired on
**blockch·ai·n**, **em·ai·l**, **tr·ai·ning**, **dom·ai·n**; `"ml"` fired on **ht·ml** — so
"blockchain ledger" spuriously got an "ML serving" component. Replaced substring tests with a
leading **word-boundary** match (`\b<cue>`): keeps prefix/stem matching ("stream"→"streaming",
"notif"→"notification") while `\bai` no longer matches "blockchain". Verified: blockchain/html/
training no longer trigger ML; real cues (AI scoring, search, realtime, email notifications) still
do. Also added a few honest cues (llm, recommend, classif, real-time, collab).

**+6 tests**. Full suite **411 pass / 1 skip**, ruff clean.

## D38 — Persona goals name the capability, not a quoted raw pain

Probed the presentation layer (investor memo, pitch outline) and the product layer (personas,
MVP scope). The **memo and pitch are correctly data-driven** — they incorporate real
market_size / competitors / mvp_scope / infra_cost when present and degrade to honest generic
phrasing only when those are empty (verified, no change). **MVP scope** handles empty/Could-only
feature sets cleanly (no change).

The one leak: **persona `goals` pasted the raw pain** — `goals=["Resolve: It is unusable",
"Resolve: no way to bulk delete"]`. The docstring says goals are "the inverse of the pains" (the
capability the user wants), so now `goals` are derived via `pain_to_feature_title`
("Reliability & stability", "Bulk delete", "Candidate ranking") and deduped, while `frustrations`
keep the raw pains (they ARE the frustrations). Completes the raw-pain-leak sweep across the
artifacts (features → D35, user stories → D37, personas → here). **+1 test**. Full suite **412
pass / 1 skip**, ruff clean.

## D39 — Live-testing fix: default provider models that actually work on current free tiers

Driving the live smoke scripts against real keys (groq + cerebras + gemini + nvidia) surfaced two
**default model IDs that 429/404 on fresh free-tier keys** — they would silently fail for any judge:
- **gemini**: `gemini-2.0-flash` now returns `429 RESOURCE_EXHAUSTED, limit: 0` on new free keys.
  `gemini-2.5-flash` still has free quota (verified live) → made it the default in `providers.py`,
  `settings.py`, and the UI catalog (`model_catalog.py`). (Even 2.5-flash's free quota is small — it
  exhausts under a full research turn; the failover chain is what makes this a non-issue in real runs.)
- **cerebras**: `llama-3.3-70b` returns `404 — model does not exist` (delisted from the free tier).
  `gpt-oss-120b` is the accessible one → new default. **Verified live: cerebras now runs a full
  research turn (24 evidence / 12 tool calls).**

Live result after the fix: **3/4 providers tool-call end-to-end** (nim, groq, cerebras); gemini is
account-quota-limited but the chain fails over past it. Offline suite stays **434 pass / 1 skip**, ruff clean.

## D40 — Live-data pain hardening: real GitHub/HN/web snippets are far noisier than test fixtures

The full live vertical (123 real evidence items) exposed the biggest quality gap: on **real**
forum/repo/web text the pain extractor produced **5/5 garbage pains**, which cascaded into junk
feature titles, persona goals, and even TRD entities (`Couple`, `Friend`). The offline tests used
clean synthetic complaints; real evidence is messier. Each garbage pain traced to a fixable cause:

| Garbage pain | Real source | Root cause → fix |
|---|---|---|
| "Couple friends … we hated the" | Show-HN **founder pitch** | pitch/"we built"/"is an open"/"designed to" → reject as DESCRIPTION |
| "4★ The Fair Hiring … is an" | GitHub **repo blurb** | leading `4★` star-count prefix → strip; pitch markers → reject |
| "Looking for Employers …" | job-fair post (`1 points, 0 comments`) | "looking for **<people-role>**" + listing-**metadata** → reject |
| "It does not exist into the repo" | GitHub missing-file issue | VCS terms (repo/readme/.txt) + missing/not-found → reject |
| "Sourcing is slower …, **and**" | review article | over-truncation → keep the full clause + trim trailing function words |

Also fixed the **sentence splitter** (`[.!?]+` → split only on punctuation *followed by whitespace*)
so `resume.txt` / `v2.0` / `U.S.` no longer fragment into junk candidates, and added comparative
complaint cues (`slower/harder/worse/fiercer`) so `pain_to_feature_title` cuts "Sourcing is slower"
→ "Sourcing" cleanly. Verified by re-running the extractor on the saved 123-evidence set: garbage
gone, the one genuine market pain survives intact, clean synthetic pains unaffected. **+5
regression tests** (the exact real snippets). Full suite **439 pass / 1 skip**, ruff clean.

> Note: pain *richness* on this run was thin (1 clean pain) mainly because **Reddit — the primary
> user-complaint source — was 403-blocked** (no OAuth keys); the remaining sources are pitch/listing
> heavy. The lever for more pains is adding `REDDIT_CLIENT_ID/SECRET`, which the tool already supports.

## D41 — GitHub Launch: actionable error on a permission-denied PAT (+ scope docs)

The live GitHub Launch (step 5) ran the full vertical fine (planned 16 issues / 6 milestones) then
got `403 "Resource not accessible by personal access token"` on `POST /user/repos` — the test PAT
was **fine-grained without Administration** permission, which can't create repos. Not a code bug
(`launch_github` already degrades gracefully and returns `created=False`), but the message was a raw
`HTTPError: 403`. Improvements:
- **Actionable failure messages**: a 401/403 on repo creation now returns "…this token can't create
  repositories — use a CLASSIC PAT with the 'repo' scope, or a fine-grained token with
  Administration: Read and write"; a 422 explains the repo name likely already exists. This reaches
  the CLI, the `/v1/runs/{id}/launch` endpoint, and the frontend Launch button.
- **Docs**: `.env.example` now states repo *creation* needs classic `repo` scope (or fine-grained
  Administration: write) — `Contents`+`Issues` is enough for research but not to create a repo.
- Also fixed `scripts/live_github_launch_smoke.py` to load `.env` before its PAT check (PR #48).

**+2 tests** (403 → actionable message, 422 → name-conflict message). Full suite **441 pass / 1
skip**, ruff clean. The happy path (mocked GitHub) and dry-run preview were already covered and pass.

## D42 — Competitor features: same chrome/truncation hygiene as pains

Re-auditing the cascade after D40 (running the deterministic downstream on the saved 123-evidence
set) showed the pain garbage was gone, but a **second leak** in the same class remained: competitor
feature claims promoted into the PRD as "Differentiator:" features were **table/nav chrome** and
**truncated** — e.g. `"Differentiator: Pricing | Hirevue Candidates: Are"` and `"… phone screens
for"`. `build_competitor_matrix` had the same gaps the pain extractor did. Added a `_clean_feature`
guard: reject claims carrying table/nav separators (`|`, `»`, `→`, `::`, `·`), trim trailing
function words, require ≥2 real words. After the fix the cascade is fully clean — pains, features,
persona goals, and TRD entities all read as real domain content (no `Couple`/`Friend`, no
`Pricing | …` chrome). **+1 test**. Full suite **442 pass / 1 skip**, ruff clean.

## D43 — Surface the 5 Launch Studio artifacts in /v1 + the frontend (no missing, no phantom)

The merged Launch Studio (PRs #51–54) produces 5 new artifacts — Brand, Legal, Funding, Name
Availability, Compliance — but they were **backend-only**: in the render registry (renderable +
exportable by id) yet absent from the `/v1` artifact catalog (`mappers.ARTIFACTS`) and the frontend
navigator. A judge running a real pipeline got a logo / legal pack / funding pack / domain report
computed but never shown — the same gap class as the earlier Explain-Why/Launch/Mermaid wiring.

**Backend (`/v1`):**
- Added all 5 to `mappers.ARTIFACTS` (id ↔ StudioState attr ↔ render name) with a producing-agent
  label each → they appear in `GET /v1/runs/{id}/artifacts` and render via `/v1/artifacts/{id}/content`.
- **No phantoms:** `artifacts_list` now filters by the orchestrator's OWN enable-gates
  (`graph._brand_enabled` … `_compliance_enabled`) — an artifact shows only if produced OR its branch
  is enabled. Compliance (default off) and availability (off under pytest) are omitted, not shown as
  forever-"queued". Made the agent label robust (no StopIteration for the new agents).

**Frontend (Artifacts page):**
- Navigator hydrates from the REAL run list (`api.runArtifacts`, mock seed when offline) → shows
  exactly what the backend produced, dropping the old phantom mock entries (market-analysis/openapi/
  investor-memo/pitch-deck) once a run is active. Added Brand/Legal/Funding categories.
- New `MarkdownArtifact` component renders the real backend markdown for every artifact without a
  bespoke view (Execution, Pitch, + all 5 Launch Studio). ```svg blocks (brand artwork) render as the
  actual logo, not XML text.

**Tested end-to-end on a fresh LIVE run** (idea: subscription-tracker): all 4 enabled Launch Studio
branches populated; `/v1` listed **9 artifacts** (5 core + brand/legal/funding/availability), every
one `complete` with the right agent and rendering real markdown (brand 6983 / legal 12110 / funding
3604 / availability 991 chars; availability shows REAL RDAP domain results). Compliance correctly
absent. **+2 tests**; full suite **535 pass / 1 skip**, ruff clean, `npm run build` ok.

## D44 — Audit-driven fixes: brand naming, pain noise (2nd pass), positioning truncation

A read-only audit of the Launch Studio agents (decision request: "find bugs, report") surfaced 3
quality bugs; this fixes them (no other behavior touched).

**BUG 1 — pain extraction still admitted garbage on noisy evidence (2nd pass after D40).** On the
subscription-tracker live run, ~10/15 "pains" were non-pains that cascaded into PRD features → MVP
scope → pitch → funding pack. Added filters to `extract_pain_points`:
- opinion-SOLICITATION questions ("What are your thoughts…", "anyone else…") — but a rhetorical
  complaint question ("Why do companies make it so hard…") is kept;
- marketing / listicle / article-title leads ("Why You Need…", "The 7 Best…");
- **Title-Case headline** detector (≥4 words mostly Capitalized = an article title, not lowercase
  user prose) — catches "When Websites Make It Hard to Cancel", "Canceling Difficult Cancellation…";
- positive idioms ("can't believe this worked", "works great") misread as complaints;
- pitch markers extended ("was born out of", "we work hard to").
Result on that evidence: garbage replaced by real complaints ("Terrible company that guarantees
delivery…", "You cannot do free trial again", "Tricks where companies deliberately make it hard to
cancel"). Clean synthetic pains unaffected.

**BUG 2 — brand name picked the wrong tokens.** `derive_name` chose the two longest words → grabbed
adjectives ("SubscriptionUnwanted"), trademarks ("UberWalking"), and the fallback re-included
articles ("AnApp"). Fixed: expanded the stop set (adjectives/verbs/generic-product words), added a
trademark denylist (uber/airbnb/…), fixed the fallback to never re-include articles, and singularize
the picked words. Now: SubscriptionTracker, DogWalking, RecruiterResume, Studio (for "an app").

**BUG 3 — positioning truncated mid-phrase.** `clean_core` capped at 8 words → "…cancels unwanted
free" (losing "trials"). Raised to 12 words + trailing function-word trim → full, clean copy.

Also a small feature-title polish: `pain_to_feature_title` now strips a leading conjunction
("And the postmortem was" → "Postmortem…"). **+6 tests**; full suite **541 pass / 1 skip**, ruff
clean, frontend `npm run build` ok.

## D45 — Backend accepts Firebase ID tokens (the proper fix for the frontend↔backend auth gap)

Live testing surfaced a hard break: after the team added Firebase auth to the frontend (PRs #51/#52),
the frontend logs in via Firebase and stores a **Firebase ID token**, but the `/v1` API only validated
its **own HMAC JWT** (tokens.py) — it had **no Firebase verification**. So Firebase tokens were rejected:
- `authedGet` survived via a silent demo-login retry (pages still hydrated),
- but **`authedPost` (Start a run) got `401` with no retry → "the app won't initialize a run."**

Fix (the proper one — backend now trusts Firebase users):
- **New `firebase_auth.py`** verifies a Firebase ID token with **google-auth** (`verify_firebase_token`):
  Google's public RS256 signature + audience (the project id) + issuer/expiry. **No service-account
  JSON** — only the project id, matching the frontend's `VITE_FIREBASE_PROJECT_ID`.
- **`current_user` (HTTP) and the WebSocket `_authed`** now accept EITHER the demo JWT OR a Firebase
  token, and auto-provision the Firebase user into the in-memory store.
- **Gated on `APS_FIREBASE_PROJECT_ID`**: unset (CI/pytest, or Firebase not configured) → the Firebase
  path is skipped entirely, so the suite stays hermetic and the demo-JWT flow is unchanged.
- `google-auth` declared as an explicit dependency; `APS_FIREBASE_PROJECT_ID` documented in `.env.example`.

Verified live: with the project id set, `POST /v1/runs` returns **201** for a Firebase-authenticated
request (was 401); demo JWT still works; bad tokens still 401. **+6 tests** (accept + provision, demo
JWT, bad-token 401, WS dual-auth, hermetic-when-unconfigured). Full suite **547 pass / 1 skip**, ruff
clean, frontend `npm run build` ok.

## D46 — OpenAI-first reliability: pin = preference, research from the chain head, real default

Live testing with a paid OpenAI key as the chain primary exposed three ways a run could still fail
even though the chain was healthy:
- **A UI model pin was a HARD LOCK.** Picking a provider in the dropdown set a single-provider model
  with NO failover (`settings.get_chat_model`); picking the default **Gemini** (daily-exhausted) →
  the run 429'd to death. Fix: when `APS_PROVIDER_CHAIN` is set, a pin becomes the **preferred head**
  of the failover chain (`prefer=`) — tried first, but still fails over. Never a lock.
- **The selector defaulted to the exhausted provider.** `/v1/models` always returned a gemini/nim
  default and only offered those two. Fix: when a chain is set, the catalog IS the chain (offers every
  active provider) and the default is the chain **primary** (e.g. OpenAI).
- **Research diversified onto exhausted free providers.** The fan-out round-robins sub-researchers
  across providers (great when pooling free quotas, a liability when one provider is unlimited and the
  others are spent). New `APS_RESEARCH_DIVERSIFY=false` makes every unit use the chain head (OpenAI) +
  failover, so research starts from the reliable primary and never lands on a dead free provider.

Verified live: a full run executed on **OpenAI only — 0 Gemini 429s, 0 failover thrash** — and
completed (score 5.9). **+3 tests** (diversify-off, pin→failover routing, model-selector path). Full
suite **549 pass / 1 skip**, ruff clean. No frontend code changed (the selector reads `/v1/models`).

---

## D47 — Research relevance gate: reject off-topic evidence before pains (intent filter)

A reviewer scored a run 2.5/10: for "Private Activity Tracker" the brief surfaced pains like
"YouTube AdBlock", "Gmail addon", "Sun position API" — evidence that merely *shared a word* with
the idea — and the PRD turned them into broken features ("However about a week", "Maintainer]").

**Root cause (corrected diagnosis):** the query layer is NOT keyword-splitting — the model
formulates its own intent-bearing queries and the fan-out angles are sharp. The real gap was that
**nothing checked relevance-to-idea**: `_compress` ranked by source-weight × richness only, and the
whole `tools/analysis/` layer had zero relevance/similarity checks. `_looks_like_noise` only asks
"does this *look like* a complaint?", so an off-topic-but-valid gripe passed straight into pains.

**Decision:** add an "evidence quality" gate. New deterministic tool
`tools/analysis/score_evidence_relevance.py` scores each item 0–1 by lexical overlap of the idea's
distinctive noun stems (`_text.tokenize` + `_inflect.singularize`) vs. the evidence text, and tags
`Evidence.relevance`. In `_compress` the gate filters the **pain-extraction input** to the relevant
subset (where the garbage manifested), while competitor/market extraction keep the FULL set.

**Why pain-only, not global:** pains→features were the garbage; competitors already have a denylist
and TAM has a money/floor gate. Crucially, a *real* competitor can be on-topic while sharing few of
the idea's exact words ("SAST scanning" vs "security review") — a global lexical drop would wrongly
remove it (proven by `test_noisy_idea_quality`, which requires Zeropath to survive). So lexical
relevance gates the layer it can gate safely; the rest rely on their existing gates.

**Hybrid (per the approved design):** the deterministic gate is the always-on backstop; an optional
LLM refinement (`research/_relevance.py`) rescues borderline items, gated hard on
`APS_ENABLE_RELEVANCE_LLM` + a key + not-pytest, so the suite stays hermetic.

**Also fixed (fragment cleanup, `_text.py`):** orphaned leading conjunctions ("However/When…"),
subordinate-clause-lead clauses (clean_label now skips them for the real subject), relative clauses
("API that gives me" → head noun "API"), and stray brackets ("Maintainer]" → "Maintainer").

**Contract (additive, approved):** `Evidence.relevance: float | None` and
`ResearchReturn.evidence_relevance: float`. **Floor guard:** when nothing scores on-topic, keep the
top-K by score for pains and mark the brief `degraded` / `degrade_reason="low_relevance"` — never
silently emit zero. **Flags:** `APS_ENABLE_RELEVANCE_GATE` (default on; off = byte-identical prior
behavior), `APS_RELEVANCE_MIN=0.15`, `APS_ENABLE_RELEVANCE_LLM` (default off). Registry 68→69.
**+12 tests** (relevance scorer/gate, fragment fixes, off-topic-pain integration); full suite
**561 pass / 1 skip**, hermetic.

---

## D48 — Intent-based query planning: ask on-topic questions at the source (Phase 1)

D47 (the relevance gate) fixed the DOWNSTREAM — it drops off-topic evidence before it becomes a
pain/feature. D48 fixes the SOURCE: make retrieval ask on-topic questions so the off-topic material
is never pulled. Two gaps in the planning layer:

- **Fan-out sub-questions were vague.** `plan_subtopics` made an LLM call but its prompt + fallback
  pushed generic CATEGORY LABELS ("user pain points", "competitors & pricing") — not idea-anchored
  sub-questions. Under pytest (no key) it always returns the fallback, so the fallback had to carry
  the sharpness. Fix: `_PLAN_SYSTEM` rewritten (ODR `lead_researcher_prompt` + `research_lead_agent.md`
  scoping — "specific standalone sub-question that NAMES this idea's domain/audience/problem, one core
  objective, be very clear and specific", with a worked example); `_FALLBACK_SUBTOPICS` → a function
  `_fallback_subtopics(idea,k)` that interpolates the idea core.
- **No explicit query planning.** Nothing turned the idea into concrete search phrases. New
  `plan_queries(idea)` (one cheap LLM call, adapted from ODR local-deep-researcher
  `query_writer_instructions`) emits N=6 targeted, idea-anchored phrases spanning domain / audience /
  competitors / complaints, with a deterministic `_fallback_queries` (templated idea core) for the
  no-key/pytest/keyless path.

**Wiring (one planning LLM call per path — kind to free-tier 429s):**
- Fan-out: sharper `plan_subtopics` sub-questions drive it (no extra call).
- Single-unit `run_research`: `gather_evidence(idea, seed_queries=plan_queries(idea))` — seed phrases
  appended to the task so the model starts on-topic (lazy import to avoid the agent↔supervisor cycle).
- Keyless: each no-key tool is asked the top-K (3) planned phrases instead of one bare token-query;
  dedupe + the D47 relevance gate clean the merged union.

**Flag:** `APS_ENABLE_QUERY_PLANNING` (default on; off ⇒ byte-identical — no seeding, original generic
fallback sub-topics, single keyless token-query). `APS_QUERY_PLAN_COUNT=6`. Stacks on the D47 branch.
**+8 tests** (fallback-path hermetic: idea-anchored/deduped/deterministic, flag-off generic, keyless
issues planned phrases). Full suite **569 pass / 1 skip**, ruff clean. Live (NIM) verified: sub-questions
and phrases are sharp and idea-anchored.

---

## D49 — Relevance judge + pain validation + entity allow-list (quality hardening)

Closes the remaining quality leaks after D47 (relevance gate) and D48 (query planning), in three
parts (the feature-synthesis rewrite is a separate follow-up):

- **Phase 3 — language-level relevance judge (ODR's actual enforcement point).** The deterministic
  lexical gate can't disambiguate word senses — a particle-physics "CMS Strip Tracker" paper shares
  the word with an activity-tracker app. Two fixes: (a) folded the pasted `relevance_gate.py`'s
  improvements INTO the existing `score_evidence_relevance.py` — a `_related` morphology matcher
  (shared-prefix ≥4 chars / ≥60%, so private~privacy, tracker~tracking match — a singular-stem
  intersection missed these) and a `_JUNK` lexicon that hard-rejects off-domain spam ("Stake bonus",
  sales/recruiting jobs) sharing an incidental word; (b) `research/_relevance.py` `refine`→`judge`:
  the LLM pass now KEEPS-ONLY-RELEVANT (adapting ODR `compress_research_system_prompt`), discarding
  lexical false-positives AND rescuing borderline true-positives, not just rescuing. `_compress`
  calls `judge`. Gated exactly as before (`APS_ENABLE_RELEVANCE_LLM` + key + not-pytest) → hermetic;
  an empty/garbage verdict falls back to the deterministic set (never zeroes the brief).
- **Phase 4a — pain validation.** `extract_pain_points` adds a `_PRODUCT_DESC` rejecter: a generic
  "X is a <…> tool/app/platform/library/…" blurb ("ZeroTrace is a powerful ethical hacking tool") is
  a product description, not a complaint, and is barred — UNLESS a real complaint follows it
  ("…tracker but idle detection fails" still yields the pain, via `_PRODUCT_DESC_COMPLAINT`).
- **Phase 4c — entity allow-list (the `/howevers` bug).** `design_data_model._STOP_ENTITY` gains the
  continuation/subordinating conjunctions already in `_text._CLAUSE_SKIP_LEAD` (however/therefore/
  moreover/…), so a "However…" fragment can never mint a `However` entity / `/howevers` API path.

Reconciliation: NO duplicate `relevance_gate.py` tool — its ideas live in `score_evidence_relevance`.
No new flag (Phase 3b reuses `APS_ENABLE_RELEVANCE_LLM`; 3a/4a/4c are always-on, test-pinned).
**+9 tests** (morphology/junk, the judge keep/discard/rescue + hermetic no-op, product-desc
validation, /howevers). Full suite **578 pass / 1 skip**, ruff clean. **Live (NIM) verified:** the
judge kept "ActivityWatch" and discarded "CMS Strip Tracker"/"GLAST Tracker". Follow-up: Phase 4b
feature synthesis (cluster pains → themed features).

---

## D50 — Feature synthesis: cluster pains into themes, don't paste one-per-pain (Phase 4b)

The follow-up to D49. `prioritize_features` derived ONE feature per pain (`pain_to_feature_title`
per pain + a title-lowercase dedup). That pastes near-duplicate features and loses cross-pain
signal. Now it SYNTHESIZES (`synthesize_pain_features`):

1. name each pain's theme via `pain_to_feature_title` (already a clean noun phrase, never a fragment);
2. group pains whose title token-sets are equal (merges exact + plural/inflection dups, e.g.
   "Export"/"Exports"), keeping the shortest label and the MAX severity in the cluster;
3. subset-merge a specific theme into the general one it extends ("Export quickly" → "Export");
4. emit ONE feature per surviving theme, priority = max cluster severity, description aggregating
   the grounding pains ("Synthesized from N related user pains: …").

**Floor-safe by construction:** clustering is on the *synthesized title token-set*, NOT raw keywords —
so genuinely distinct pains ("pain 0/1/2", differing only by a number) stay distinct and the W3 floor
holds, while only overlapping pains collapse. The table-stakes + differentiator floor + max-cap + sort
logic is unchanged, and the single-pain description format is byte-identical to before (composition
tests untouched). Chose title-token clustering over the `cluster_themes` keyword approach precisely
because keyword clustering merges "pain 0/1/2" into one and breaks the no-competitor floor test.

**+6 tests** (collapse/distinct/plural-merge/max-severity/grounding/clean-title). Full suite
**584 pass / 1 skip**, ruff clean. Live-equivalent verified: 5 overlapping pains → 3 themed features
(Export + Activity-tracker each merge 2 pains, priority lifted to the max severity).

---

## D51 — Lock the relevance work with an eval (Phase 5)

The research-quality program (D47–D50) is now guarded by eval metrics so it can't silently regress.
Three new scorers in `tests/evals/scorers.py`, wired into `run_eval.py`'s report and hard-asserted by
a hermetic CI test (`tests/unit/test_relevance_eval.py`):

- **E12 `evidence_relevance_rate(idea, evidence)`** — % of evidence scoring at/above the threshold
  for the idea (target >= 0.8). The headline guard against junk flowing back in.
- **E13 `off_topic_rejection_rate(idea, junk)`** — % of KNOWN-junk fixtures the gate rejects (target
  1.0). Seeded from `tests/evals/fixtures/offtopic.json` — the exact spam the advisor flagged (sales
  jobs, "Stake bonus", sun-position API, YouTube/Google-container noise). The CI test asserts ALL are
  rejected and that none reach the pains end-to-end through `_compress`.
- **E14 `feature_titles_clean(prd)`** — no PRD feature title is a raw fragment (leads with
  However/When/Implement:, carries a stray bracket or template marker). Asserted on hand-built bad
  titles AND on the real stub→product pipeline.

The E14 metric immediately earned its keep: it caught a real artifact — the degraded stub's pain
"[stub] users report friction…" produced the title "Stub] users report friction" (leaked `]`). Fixed
in `_text.clean_label` with a leading-"[label]"-prefix strip (improves any fixture/stub-labelled
text; "Maintainer]" and normal titles unchanged).

**+6 hermetic tests**; full suite **590 pass / 1 skip**, ruff clean. **Live (NIM) on a real run**
(g07 privacy habit tracker): e2e+prd_valid, 31 evidence, **relevance_rate 0.871 (>= 0.8 met)**, 5
features, floor met, titles clean — the pipeline meets every target end-to-end. Implemented on a fresh
branch off `main` (which by now carries the merged D47–D50).
