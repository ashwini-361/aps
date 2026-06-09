# decision.md — deviations from the plan, and why

> Companion to [`memory.md`](memory.md). Each entry is a place where the original plan
> (memory.md / the repo's docs) was changed during implementation, the **reason**, and
> **what improved**. If a decision in memory.md caused a problem, the fix is recorded here.

Scope reminder: we implemented everything **except `frontend/` and `orchestrator/`**
(left untouched on request), plus we never edited the frozen contract
`src/aps/state/models.py`, nor `config/`, `api/`, or `agents/research/` (P1/P3).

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

## What did NOT change (guardrails honored)

- `src/aps/state/models.py` — frozen contract, untouched.
- `src/aps/orchestrator/**`, `frontend/**` — left as-is per request.
- `src/aps/api/**`, `src/aps/config/**`, `src/aps/agents/research/**` — P1/P3, untouched.
- The 52-tool count, per-agent scoping (≤20 visible), and typed composition chain — all
  preserved exactly as the design intended.
