"""aps.api.main — FastAPI surface (P3 builds the frontend against this; P1 fills it).

Implements docs/API_CONTRACT.md: POST /runs, GET /runs/{id}, GET /runs/{id}/events (SSE),
GET /runs/{id}/artifacts/{name}. Auth header X-APS-Key. Runs execute async; events
stream from the orchestrator EventBus.
"""
from __future__ import annotations
import uuid
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from aps.config.settings import get_settings

app = FastAPI(title="Autonomous Product Studio")
_RUNS: dict[str, dict] = {}   # v1 in-memory store (ADR-0003)


class StartReq(BaseModel):
    idea: str
    config: dict | None = None


def _auth(key: str | None) -> None:
    if key != get_settings().api_key:
        raise HTTPException(401, "bad api key")


@app.post("/runs", status_code=202)
def start_run(req: StartReq, x_aps_key: str | None = Header(default=None)):
    _auth(x_aps_key)
    run_id = "run_" + uuid.uuid4().hex[:6]
    _RUNS[run_id] = {"run_id": run_id, "idea": req.idea, "status": "running"}
    # TODO(P1): launch orchestrator.run_sync in a background task, wire EventBus.
    return _RUNS[run_id]


@app.get("/runs/{run_id}")
def get_run(run_id: str, x_aps_key: str | None = Header(default=None)):
    _auth(x_aps_key)
    if run_id not in _RUNS:
        raise HTTPException(404, "no such run")
    return _RUNS[run_id]


@app.get("/runs/{run_id}/events")
def stream(run_id: str):
    # TODO(P1): subscribe to EventBus(run_id), yield 'event: <type>\ndata: <json>\n\n'
    async def gen():
        yield "event: run_complete\ndata: {}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/runs/{run_id}/artifacts/{name}")
def artifact(run_id: str, name: str, x_aps_key: str | None = Header(default=None)):
    _auth(x_aps_key)
    raise HTTPException(404, "TODO(P1): return artifact body")
