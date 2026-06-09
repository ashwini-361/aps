# API_CONTRACT.md — Backend ⇄ Frontend contract

**Owner:** P1 (defines) + P3 (consumes) · **Frozen Day 1** · change via `contract:` PR.

P3 builds the entire UI against *this document* and the mock server — never against
agent code. P1 makes the real API satisfy these shapes.

Base URL: `/` · Auth: header `X-APS-Key: <APS_API_KEY>` on every request.

---

## 1. Start a run

```
POST /runs
Content-Type: application/json
{
  "idea": "Build an AI SaaS for resume screening",
  "config": { "model": "gemini", "max_tool_calls": 40 }   // optional
}
→ 202 Accepted
{ "run_id": "run_a1b2c3", "status": "running", "created_at": "2026-..Z" }
```

`status` ∈ `queued | running | complete | failed`.

---

## 2. Get run state (poll-friendly snapshot)

```
GET /runs/{run_id}
→ 200
{
  "run_id": "run_a1b2c3",
  "idea": "...",
  "status": "running",
  "current_agent": "research",            // null when done
  "artifacts": {                          // present once each is ready
    "research": { ...ResearchReturn },
    "prd": { ...PRD },
    "trd": null,
    "execution": null,
    "pitch": null
  },
  "tool_calls": 18,
  "started_at": "...", "finished_at": null
}
```

---

## 3. Live event stream (SSE) — the timeline UI

```
GET /runs/{run_id}/events        Accept: text/event-stream
```

Each SSE message: `event: <type>\ndata: <json>\n\n`. Event types and payloads:

```
event: agent_start
data: { "agent": "research", "ts": "...Z" }

event: tool_call
data: { "agent": "research", "tool": "github_list_issues",
        "args": { "repo": "...", "query": "..." }, "ts": "...Z" }

event: tool_result
data: { "tool": "github_list_issues", "ok": true,
        "evidence_count": 7, "duration_ms": 812, "ts": "...Z" }

event: artifact_ready
data: { "name": "research", "ts": "...Z" }      // fetch via /artifacts/research

event: agent_end
data: { "agent": "research", "ts": "...Z" }

event: error
data: { "scope": "tool", "tool": "reddit_search", "message": "rate limited", "ts": "...Z" }

event: run_complete
data: { "status": "complete", "tool_calls": 31, "ts": "...Z" }
```

Client: `const es = new EventSource('/runs/'+id+'/events')`; render `tool_call` /
`tool_result` as a live stream, flip agent status on `agent_start`/`agent_end`,
refetch artifact on `artifact_ready`.

---

## 4. Fetch one artifact

```
GET /runs/{run_id}/artifacts/{name}        name ∈ research|prd|trd|execution|pitch
→ 200  { "name": "prd", "schema": "PRD", "body": { ...typed object... } }

GET /runs/{run_id}/artifacts/{name}?format=md
→ 200  text/markdown    (human-readable rendering for the viewer / download)
```

---

## 5. Artifact body shapes (mirror of `state/models.py`)

```ts
type Evidence   = { source: string; url: string; title?: string; snippet: string; retrieved_at: string };
type Competitor = { name: string; url?: string; features: string[]; pricing?: string; notes?: string };
type PainPoint  = { text: string; severity: "low"|"med"|"high"; source_evidence: Evidence[] };
type Persona    = { name: string; role: string; goals: string[]; frustrations: string[] };
type Feature    = { title: string; description: string; priority: string };

type ResearchReturn = {
  idea: string; market_size: string;
  competitors: Competitor[]; pain_points: PainPoint[]; evidence: Evidence[];
};
type PRD = {
  idea: string; personas: Persona[]; features: Feature[];
  mvp_scope: string; requirements: string[]; sources: Evidence[];
};
type TRD          = { data_model: object; api_spec: object /*OpenAPI*/; stack: string[]; scale_estimate: string };
type ExecutionPlan= { repo_plan: object; backlog: object[]; sprints: object[]; roadmap: string; infra_cost: string };
type PitchPackage = { pitch_outline: string; demo_script: string; investor_memo: string };
```

---

## 6. Errors

```
4xx/5xx → { "error": { "code": "rate_limited"|"bad_request"|"internal", "message": "..." } }
```
The run itself does not fail on a single tool error — those surface as `event: error`
in the stream and the run continues (TRD §7).

---

## 7. Mock server (P3 unblock, Day 1)

`uvicorn aps.api.mock:app` serves all of the above by replaying
`tests/evals/fixtures/sample_run.json` over the real SSE contract with realistic
timing. The whole frontend is buildable before the orchestrator exists.
