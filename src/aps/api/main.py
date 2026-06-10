"""aps.api.main — FastAPI surface wired to the orchestrator.

Implements docs/API_CONTRACT.md: POST /runs, GET /runs/{id}, GET /runs/{id}/events (SSE),
GET /runs/{id}/artifacts/{name}. Auth header X-APS-Key. A run executes in a background
thread (run_sync is synchronous); lifecycle Events are streamed from the EventBus by
polling its per-run history, which is thread-safe across the worker thread and the loop.

This is the backend boundary the React frontend consumes; the frontend itself is separate.
"""
from __future__ import annotations

import asyncio
import json
import threading
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from aps.config.settings import get_settings, describe_runtime
from aps.state.models import StudioState, RunStatus, Event
from aps.orchestrator.events import EventBus
from aps.orchestrator.graph import run_sync
from aps.infra.metrics import setup_metrics
from aps.infra.logging import get_logger
from aps.infra import artifact_store

_LOG = get_logger("aps.api")


@asynccontextmanager
async def _lifespan(app: FastAPI):
    # First line in the server log makes a key/provider misconfig obvious immediately,
    # instead of it surfacing only as silent `degraded` artifacts later.
    _LOG.info("aps_api_startup", runtime=describe_runtime())
    yield


app = FastAPI(title="Autonomous Product Studio", lifespan=_lifespan)
setup_metrics(app)   # mounts /metrics when prometheus_client is installed (no-op otherwise)

# v1 in-memory stores (ADR-0003)
_RUNS: dict[str, dict] = {}
_STATES: dict[str, StudioState] = {}
_BUSES: dict[str, EventBus] = {}

_ARTIFACTS = ("research", "prd", "trd", "execution", "pitch")


class StartReq(BaseModel):
    idea: str
    config: dict | None = None


def _auth(key: str | None) -> None:
    if key != get_settings().api_key:
        raise HTTPException(401, "bad api key")


def _run_in_background(run_id: str, idea: str) -> None:
    bus = _BUSES[run_id]
    try:
        state = run_sync(idea, bus, run_id=run_id)
        _STATES[run_id] = state
        _RUNS[run_id]["status"] = state.status.value   # complete | degraded | failed (honest)
        _RUNS[run_id]["artifacts"] = [a for a in _ARTIFACTS if getattr(state, a) is not None]
        artifact_store.save_run(run_id, state)   # durable: survives restart, inspectable on disk
    except Exception as e:  # never leave a run hanging
        _RUNS[run_id]["status"] = RunStatus.FAILED.value
        _RUNS[run_id]["error"] = str(e)[:300]
        bus.publish(run_id, Event(type="run_failed", data={"error": str(e)[:300]}))


@app.post("/runs", status_code=202)
def start_run(req: StartReq, x_aps_key: str | None = Header(default=None)):
    _auth(x_aps_key)
    run_id = "run_" + uuid.uuid4().hex[:6]
    _BUSES[run_id] = EventBus()
    _RUNS[run_id] = {"run_id": run_id, "idea": req.idea,
                     "status": RunStatus.RUNNING.value, "artifacts": []}
    threading.Thread(target=_run_in_background, args=(run_id, req.idea), daemon=True).start()
    return _RUNS[run_id]


@app.get("/runs/{run_id}")
def get_run(run_id: str, x_aps_key: str | None = Header(default=None)):
    _auth(x_aps_key)
    if run_id in _RUNS:
        return _RUNS[run_id]
    meta = artifact_store.load_meta(run_id)   # read-through: run from a previous process
    if meta is not None:
        return meta
    raise HTTPException(404, "no such run")


@app.get("/runs/{run_id}/events")
def stream(run_id: str):
    if run_id not in _BUSES:
        raise HTTPException(404, "no such run")
    bus = _BUSES[run_id]

    async def gen():
        sent = 0
        # ~2 min safety cap so a stuck run can't hold the connection forever
        for _ in range(600):
            history = bus.history(run_id)
            while sent < len(history):
                ev = history[sent]
                sent += 1
                yield f"event: {ev.type}\ndata: {json.dumps(ev.data, default=str)}\n\n"
                if ev.type in ("run_complete", "run_failed"):
                    return
            await asyncio.sleep(0.2)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/runs/{run_id}/artifacts/{name}")
def artifact(run_id: str, name: str, x_aps_key: str | None = Header(default=None)):
    _auth(x_aps_key)
    if name not in _ARTIFACTS:
        raise HTTPException(404, f"unknown artifact '{name}'")
    state = _STATES.get(run_id)
    if state is not None:
        obj = getattr(state, name)
        if obj is None:
            raise HTTPException(404, f"artifact '{name}' not produced")
        return obj.model_dump()
    # read-through: serve from the file store (run finished in a previous process)
    obj = artifact_store.load_artifact(run_id, name)
    if obj is None:
        raise HTTPException(404, "run not finished or unknown")
    return obj
