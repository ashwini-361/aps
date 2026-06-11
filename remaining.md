# remaining.md — the road from "great engine" to "winning demo"

> **Honest thesis (from the judge lens):** APS today is a *technically excellent backend*
> that still reads as "idea → research → generate documents." Judges will ask the killer
> question — *"why can't I do this with ChatGPT + a good prompt?"* The answer has to be
> **visible in 90 seconds**: a stunning live UI, traceable evidence, and the system
> **taking real actions** (a GitHub repo, a score, a debate) — not just emitting Markdown.
>
> This doc is the checklist to get there. Engine work is mostly done; the win is in the
> **demo/novelty layer**.

---

## 1. Where we actually are (honest %)

| Layer | What it covers | Done | Notes |
|---|---|---:|---|
| **Engine / backend** | orchestration · 52 tools · research fan-out · artifacts · API · infra · eval · 201 tests | **~90%** | This is genuinely strong and judge-credible. Don't spend more here. |
| **Frontend / demo UX** | React app · live timeline · evidence graph · replay · artifact viewer | **~55%** | 4-page design shipped (`front-architect`) + **wired to the backend** on `feat/frontend-backend-wiring` (run console, model selector, live SSE, artifact/score/debate/explain viewer, real stats). Remaining: per-tool live stream, clickable citations, Evidence Graph, Replay. **Wiring spec: [docs/WIREFRAMES.md](docs/WIREFRAMES.md) + [docs/API_CONTRACT.md](docs/API_CONTRACT.md).** |
| **Action-taking / novelty** | GitHub gen · startup score · debate · explain-why · export | **~15%** | Building blocks exist (analysis tools, repo_plan, citations, Markdown renderer) but no "wow" feature is wired. |

**Weighted "winning-product" completion ≈ 40–45%.**
(Engine 40% × 0.9 + Frontend 35% × 0.05 + Novelty 25% × 0.15.)

> Translation: you've built the hard, un-fakeable 90% that most teams *can't*. The remaining
> 55–60% is the 1–2 day "demo magic" layer that most teams over-invest in and you've
> under-invested in. Closing it is what moves you from *top-30%* to *finalist/contender*.

---

## 2. What already exists to build on (so the gap is smaller than it looks)

| Winning feature | Backend already in place | What's actually missing |
|---|---|---|
| Live agent timeline | ✅ SSE event stream (`/runs/{id}/events`), full `EventBus` history | the React view that renders it |
| Agent **Replay** | ✅ every run's events + `state.json` persisted in `artifact_store` | a frontend "scrubber" that replays stored events |
| **Evidence graph** | ✅ `Evidence` linked to pains → `composition` event on Research→PRD handoff | a graph viz (source → pain → requirement → arch) |
| **Explain-Why / Judge Mode** | ✅ PRD requirements already carry inline citations; renderer surfaces them | per-feature "why + confidence" payload + UI button |
| **Architecture diagram** | ✅ TRD has entities, OpenAPI paths, components/data-flow | a renderer that emits **Mermaid** + a frontend display |
| **Startup Score** | ✅ `estimate_market_size`, `rank_opportunities`, `sentiment_breakdown`, `build_competitor_matrix` | a scoring tool/agent that combines them into 0–10 |
| **GitHub generation** | ✅ Execution agent emits `repo_plan` + `backlog` (issues-ready) | a tool that calls the GitHub API to create repo/README/issues |
| **One-click export** | ✅ Markdown renderer + `?format=md` | PDF/Notion/zip-bundle endpoints |
| **Autonomous debate** | ✅ multi-agent + scoped-tools pattern, research brief as input | a Risk/skeptic agent + a verdict synthesizer |

**Most of these are 60–80% backend-complete.** The work is mostly *surfacing* and *visualizing*.

---

## 3. The roadmap (checkboxes, prioritized by demo-impact ÷ effort)

Legend — effort: **S** ≤½ day · **M** 1–2 days · **L** 3+ days. Impact: ⭐ (1–5, demo wow).

### 🥇 TIER 1 — must-have to win (the demo *is* these)

- [x] **T1.1 — Stunning React frontend shell** · L · ⭐⭐⭐⭐⭐ — ✅ 4 pages shipped + wired
  - [x] Run console: idea → `POST /runs`, status badge (running/**degraded**/complete/failed)
  - [x] Dark, polished layout (Pipeline / Dashboard / Artifacts / System)
  - [x] Wired to the real API (`feat/frontend-backend-wiring`); bindings in `docs/WIREFRAMES.md`
- [◑] **T1.2 — Live pipeline timeline (SSE)** · M · ⭐⭐⭐⭐⭐ — partial
  - [x] Subscribe to `/runs/{id}/events`; stream agent/unit/`composition` events; flip the 5 stages
  - [ ] Per-tool **`tool_call`/`tool_result`** stream — **backend doesn't emit these yet** (add to unblock)
  - [ ] Distinct 3-parallel-sub-researcher visual (events exist: `research_unit_*` / `research_diversified`)
- [◑] **T1.3 — Artifact viewer with clickable citations** · M · ⭐⭐⭐⭐ — partial
  - [x] Render each artifact via `?format=md` (+ TRD `?format=mermaid` source) + Score/Debate/Explain
  - [ ] **Clickable inline citations** (typed render so each requirement links to its `Evidence.url`)
  - [ ] Download buttons (JSON + Markdown — endpoints already exist)
- [x] **T1.4 — Startup Score** · M · ⭐⭐⭐⭐⭐ — ✅ done (`src/aps/scoring/`, `GET /runs/{id}/score[?format=md]`, demo prints it)
  - [ ] New analysis/scoring step: Market Opportunity, Competition, Technical Difficulty, Monetization, Founder Velocity → 0–10 each + overall, **each grounded in evidence**
  - [ ] Reuse `estimate_market_size` / `rank_opportunities` / `sentiment_breakdown` / competitor matrix
  - [ ] Render as a scorecard (badges) — "people love scores, judges love benchmarks"
- [ ] **T1.5 — Agent Replay** · M · ⭐⭐⭐⭐⭐
  - [ ] Frontend scrubber that replays a finished run's stored events (fast-forwardable)
  - [ ] Backend is ready (events + `state.json` in `artifact_store`); add a `GET /runs/{id}/replay` that streams history at a chosen speed if needed

### 🥈 TIER 2 — very strong differentiators (pick 1–2 to actually finish)

- [ ] **T2.1 — Evidence Graph** · L · ⭐⭐⭐⭐⭐
  - [ ] Interactive node graph: `Source → Pain Point → PRD Requirement → Architecture Decision`
  - [ ] Backend: emit an explicit traceability map (extend the `composition` event with edges); frontend: render with a graph lib (react-flow / cytoscape)
  - [ ] *Almost nobody builds this* — highest novelty payoff
- [x] **T2.2 — Architecture Visualizer** · M · ⭐⭐⭐⭐ — ✅ done
  - [x] `render/architecture_mmd.py`: TRD → **Mermaid** system flowchart + ER diagram
  - [x] `?format=mermaid` on the TRD artifact endpoint; demo drops `trd.mermaid.md`
- [x] **T2.3 — Autonomous Debate (Risk agent)** · M · ⭐⭐⭐⭐⭐ — ✅ done
  - [x] Skeptic agent (`run_risk`) argues *against*, grounded in the same evidence
  - [x] Verdict synthesizer (`run_debate`): Build / Pivot / Don't + confidence; `GET /runs/{id}/debate[?format=md]`
- [x] **T2.4 — GitHub "Launch Mode"** · M–L · ⭐⭐⭐⭐⭐ — ✅ done (real GitHub REST API)
  - [x] `src/aps/launch/`: from PRD + ExecutionPlan, create repo + README + milestones + issues
  - [x] `POST /runs/{id}/launch/github` (real with PAT; preview without); live smoke script
- [x] **T2.5 — Explain-Why / Judge Mode** · S–M · ⭐⭐⭐⭐ — ✅ done (backend)
  - [x] Per feature: the pain/competitor it came from, grounding evidence, a confidence score
  - [x] `src/aps/explain/` + `GET /runs/{id}/explain[?format=md]`; frontend "Explain why" button → still frontend

### 🥉 TIER 3 — nice-to-have polish (only if time)

- [ ] **T3.1 — One-click export: PDF** · S · ⭐⭐⭐ (Markdown → PDF via a converter)
- [ ] **T3.2 — Export: Notion / Linear / Slack** · M · ⭐⭐⭐
- [ ] **T3.3 — Export: full zip bundle** (all artifacts JSON + MD + diagrams) · S · ⭐⭐
- [ ] **T3.4 — Deploy** (Docker + a hosted URL + `/healthz`) so judges can click, not clone · M · ⭐⭐⭐

---

## 4. Suggested sequencing (if ~3–4 days remain)

| Day | Focus | Outcome |
|---|---|---|
| **1** | T1.1 + T1.2 (frontend shell + live SSE timeline) | the run is *watchable* — the single biggest demo upgrade |
| **2** | T1.3 + T1.4 (artifact viewer + Startup Score) | output looks like a product, not a doc dump; a memorable benchmark |
| **3** | T1.5 + ONE Tier-2 (pick T2.1 Evidence Graph **or** T2.3 Debate **or** T2.4 GitHub) | replay + one "nobody else has this" moment |
| **4** | T2.2 Architecture diagram + T3.4 deploy + demo script | visual wow + a clickable link + a rehearsed 3-min story |

> **Don't** add more backend tools or agents for their own sake — Req-1 is already won.
> Every remaining hour should buy **visible** value.

---

## 5. The 3-minute demo narrative (this is what actually wins)

1. **Hook (15s):** "Most 'AI startup' tools are a prompt. APS is an autonomous studio that
   *acts*." Type one idea. Hit run.
2. **Live proof (45s):** the timeline streams — 3 sub-researchers fire in parallel, tools
   light up, evidence count climbs. *"That's the model choosing among 20+ live sources —
   not a script."*
3. **Traceability (30s):** open the Evidence Graph — click a Reddit complaint → see it become
   a PRD requirement → an architecture decision. *"Every claim is grounded and clickable."*
4. **Judgment (30s):** show the Startup Score + the Debate verdict. *"It doesn't just build —
   it has an opinion, with reasons."*
5. **Tangible (30s):** `✓ GitHub Repository Generated` → click the live repo with issues
   already filed. *"From one sentence to a real project skeleton in 90 seconds."*
6. **Close (10s):** "Research → PRD → TRD → Roadmap → a real repo. An autonomous startup team,
   operating in real time."

---

## 6. Definition of "winning-ready"

- [ ] A judge can run it from a **browser** (not a terminal) and *watch* it work.
- [ ] At least **one tangible action** taken (GitHub repo or a deployed landing page).
- [ ] At least **one "nobody else has this"** feature finished (Evidence Graph / Debate / Replay).
- [ ] A **Startup Score** + **Explain-Why** so the system visibly *reasons*, not just *generates*.
- [ ] A rehearsed **3-minute demo** that front-loads the live, un-fakeable parts.
- [ ] The engine stays green (201 tests) and honest (degraded/failed never lie).

> **Bottom line:** you're ~90% on the part judges can't fake and ~40–45% on the part judges
> can *see*. Spend every remaining hour on what they can see — and make it *act*, not just *write*.
