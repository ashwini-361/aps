# WIREFRAMES.md — Frontend wireframes (P3)

Low-fidelity layouts for the three screens that matter. The goal of the UI is to let
a reviewer *see real work happening* — live tool calls and cited evidence — not a
pretty wrapper over a black box. Build against [API_CONTRACT.md](API_CONTRACT.md) +
the mock server.

---

## Screen 1 — Run Console (landing / start a run)

```
┌──────────────────────────────────────────────────────────────────┐
│  Autonomous Product Studio                            [docs] [⚙]   │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│     Turn an idea into a startup execution package.                 │
│                                                                    │
│   ┌────────────────────────────────────────────────────────────┐ │
│   │  Build an AI SaaS for resume screening_                      │ │
│   └────────────────────────────────────────────────────────────┘ │
│                                                                    │
│   model: [ Gemini ▾ ]   max tool calls: [ 40 ]      [ ▶ Run ]      │
│                                                                    │
│   Recent runs                                                      │
│   • run_a1b2c3   "resume screening"        complete   31 calls  →  │
│   • run_9f8e7d   "camera gear rental"      complete   27 calls  →  │
└──────────────────────────────────────────────────────────────────┘
```
**Actions:** `▶ Run` → `POST /runs` → navigate to Screen 2 with `run_id`.
**State:** `idea`, `config`, `recentRuns[]`.

---

## Screen 2 — Live Pipeline (the money shot for reviewers)

```
┌──────────────────────────────────────────────────────────────────┐
│  run_a1b2c3   "Build an AI SaaS for resume screening"   ● running  │
├───────────────┬──────────────────────────────────────────────────┤
│ PIPELINE      │  LIVE TOOL STREAM                                  │
│               │                                                    │
│ ● Research ⟳  │  ▸ github_list_issues  repo=foo/bar  ✓ 7 evidence  │
│ ○ Product     │  ▸ hn_search           "resume ai"   ✓ 12 evidence │
│ ○ Architecture│  ▸ reddit_search       "ats pain"    ⚠ rate limited│
│ ○ Execution   │  ▸ extract_pain_points               ✓             │
│ ○ Presentation│  ▸ estimate_market_size              ⟳ running...   │
│               │                                                    │
│ 18 tool calls │  ────────────────────────────────────────────────│
│ 6 sources     │  EVIDENCE  (live)                                  │
│               │  [GitHub] "ATS rejects valid resumes" → issue #214 │
│               │  [HN]     "every ATS is broken" → news.yc/item...  │
│               │  [Reddit] "recruiters hate keyword stuffing"       │
└───────────────┴──────────────────────────────────────────────────┘
```
**Left rail:** agent list; each flips `○ → ⟳ → ●` on `agent_start`/`agent_end`.
Counters from event stream.
**Center top:** scrolling `tool_call` / `tool_result` events (icon = ok/⚠/running).
**Center bottom:** evidence accumulates as tools return; source tag + link.
**State (from SSE):** `agents{status}`, `toolEvents[]`, `evidence[]`, `counts`.
On `artifact_ready` show a toast + enable that artifact in Screen 3.

---

## Screen 3 — Artifact Viewer

```
┌──────────────────────────────────────────────────────────────────┐
│  run_a1b2c3   ✓ complete   31 calls   8 sources                    │
├───────────────┬──────────────────────────────────────────────────┤
│ ARTIFACTS     │  PRD                                  [⬇ md] [⬇ json]│
│               │                                                    │
│ ▸ Research     │  Personas                                          │
│ ▸ PRD     ◀   │   • Recruiter "Sam" — goals / frustrations         │
│ ▸ TRD (thin)  │   • Job-seeker "Ada" — goals / frustrations        │
│ ▸ Execution   │  Features (prioritized)                            │
│ ▸ Pitch       │   1. Bias-audited screening      [High]            │
│               │   2. Explainable rejection notes [High]            │
│               │  MVP scope: ...                                     │
│               │  Requirements                                      │
│               │   R1 ... ⟶ [GitHub #214] [HN]   ← citations inline │
│               │   R2 ... ⟶ [Reddit]                                │
└───────────────┴──────────────────────────────────────────────────┘
```
**Left rail:** artifact list; thin ones badged `(thin)`. Click → load via
`GET /artifacts/{name}`.
**Main:** typed rendering of the artifact; **requirements show inline citations**
linking back to `Evidence` (this is what sells "real work"). Download buttons hit
`?format=md` and the JSON endpoint.
**State:** `selectedArtifact`, `artifactBody`.

---

## Component inventory (suggested)

```
<App>
 ├ <RunConsole>        screen 1
 ├ <PipelineView>      screen 2  → <AgentRail> <ToolStream> <EvidenceList>
 ├ <ArtifactViewer>    screen 3  → <ArtifactRail> <PRDView> <CitationLink>
 └ <useRunEvents(id)>  hook: opens EventSource, reduces events → state
```

## Visual notes
- Keep it instrument-panel plain: monospace for tool names, status dots, generous
  whitespace. The credibility comes from *visible live data*, not decoration.
- Empty/loading/error states for every panel (NFR: graceful degradation).
- Color: status only (green ok / amber warn / grey idle / blue running). No theme bloat.
- Mobile: stack the two columns of Screen 2 vertically; timeline first.
```
