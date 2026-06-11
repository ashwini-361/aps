"""Pipeline + Dashboard + Artifacts endpoints (docs §3.4, §4, §5).

All protected by JWT (current_user). RUN_NNNN ids are resolved to the shared engine's real
StudioState; mappers.py does the shaping. A 404 surfaces as RUN_NOT_FOUND / ARTIFACT_NOT_FOUND
in the error envelope.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from aps.api.v1 import engine, mappers, mockdata
from aps.api.v1.auth import current_user
from aps.api.v1.envelope import V1Error, ok, page_meta

router = APIRouter()


class StartReq(BaseModel):
    prompt: str
    model: str | None = None      # optional per-run model (from the UI selector / GET /v1/models)
    provider: str | None = None


def _require_state(alias: str):
    st = engine.state_for(alias)
    if st is None:
        # the run exists but hasn't produced state yet — return a minimal running shell
        meta = engine.meta_for(alias)
        if meta is None:
            raise V1Error("RUN_NOT_FOUND", "Run ID does not exist.", status=404)
    return st


# --------------------------------------------------------------------------- #
# §3.4 — start a run
# --------------------------------------------------------------------------- #
@router.post("/runs", status_code=201)
def start_run(req: StartReq, user=Depends(current_user)):
    if len(req.prompt) > 500:
        raise V1Error("VALIDATION_ERROR", "Prompt must be ≤ 500 characters.", field="prompt")
    # pass the UI-selected model/provider through to the shared engine (it pins them per-run);
    # omitted → the run uses the resolved default. The engine already supports this config.
    config = {k: v for k, v in (("model", req.model), ("provider", req.provider)) if v}
    alias = engine.start_run(req.prompt, config or None)
    return ok({"runId": alias, "status": "running"})


@router.post("/runs/{alias}/cancel", status_code=202)
def cancel_run(alias: str, user=Depends(current_user)):
    """Cooperatively cancel a queued/running run (plan 2.2). 404 if the alias is unknown; the
    run unwinds at its next checkpoint into a CANCELLED terminal state."""
    if not engine.cancel_run(alias):
        raise V1Error("RUN_NOT_FOUND", "Run ID does not exist.", status=404)
    return ok({"runId": alias, "cancelling": True})


@router.get("/models")
def models(user=Depends(current_user)):
    """Selector catalog (providers → models) + the current default, from config.model_catalog —
    the same single source of truth the lean API's /models exposes."""
    from aps.config.model_catalog import catalog
    from aps.config.settings import resolved_provider, get_settings
    s = get_settings()
    prov = resolved_provider()
    default_model = s.gemini_model if prov == "gemini" else s.nim_model
    return ok({**catalog(), "default": {"provider": prov, "model": default_model}})


# --------------------------------------------------------------------------- #
# §4 — dashboard
# --------------------------------------------------------------------------- #
@router.get("/runs/{alias}")
def get_run(alias: str, user=Depends(current_user)):
    st = engine.state_for(alias)
    if st is None:
        meta = engine.meta_for(alias)
        if meta is None:
            raise V1Error("RUN_NOT_FOUND", "Run ID does not exist.", status=404)
        # running, no artifacts yet — synthesize a minimal dashboard record
        from aps.state.models import StudioState
        st = StudioState(idea=meta.get("idea", ""))
    return ok(mappers.run_dashboard(st, alias))


@router.get("/runs/{alias}/agents")
def run_agents(alias: str, user=Depends(current_user)):
    st = _state_or_shell(alias)
    return ok(mappers.agents(st, detailed=False))


@router.get("/runs/{alias}/stream")
def run_stream(alias: str, limit: int = Query(default=50),
               type: str | None = Query(default=None), user=Depends(current_user)):
    engine.resolve(alias)  # 404 if unknown
    return ok(mappers.stream_events(engine.bus_history(alias), limit=limit, type_filter=type))


@router.get("/runs/{alias}/artifacts")
def run_artifacts(alias: str, user=Depends(current_user)):
    st = _state_or_shell(alias)
    items = mappers.artifacts_list(st, detail=True)
    return ok(items, **page_meta(items))


@router.get("/runs/{alias}/viability")
def run_viability(alias: str, user=Depends(current_user)):
    return ok(mappers.viability(_state_or_shell(alias)))


@router.get("/runs/{alias}/debate")
def run_debate_route(alias: str, user=Depends(current_user)):
    return ok(mappers.debate(_state_or_shell(alias)))


@router.get("/runs/{alias}/evidence-graph")
def run_evidence_graph(alias: str, user=Depends(current_user)):
    st = _state_or_shell(alias)
    return ok(mappers.evidence_graph(st))   # REAL: pains + source links from run data


@router.get("/runs/{alias}/explain")
def run_explain(alias: str, user=Depends(current_user)):
    """Explain-Why — per PRD feature: the pain/competitor it came from, grounding evidence,
    and a confidence score (from aps.explain.explain_prd)."""
    return ok(mappers.explain(_state_or_shell(alias)))


class LaunchReq(BaseModel):
    dryRun: bool = True
    token: str | None = None     # falls back to APS_GITHUB_PAT; omit → preview only


@router.post("/runs/{alias}/launch")
def run_launch(alias: str, req: LaunchReq | None = None, user=Depends(current_user)):
    """GitHub Launch Mode — create a real repo + README + milestones + issues (with a PAT),
    or a safe preview (no token / dryRun=true)."""
    req = req or LaunchReq()
    return ok(engine.launch_github(alias, dry_run=req.dryRun, token=req.token))


@router.get("/runs/{alias}/dna")
def run_dna(alias: str, user=Depends(current_user)):
    st = _state_or_shell(alias)
    return ok(mockdata.company_dna(st.idea or "Core"))


@router.get("/runs/{alias}/timeline")
def run_timeline(alias: str, user=Depends(current_user)):
    engine.resolve(alias)
    return ok(mockdata.timeline())


# --------------------------------------------------------------------------- #
# §5 — artifacts page
# --------------------------------------------------------------------------- #
@router.get("/artifacts/{artifact_id}/content")
def artifact_content(artifact_id: str, run: str = Query(...),
                     format: str | None = Query(default=None), user=Depends(current_user)):
    st = _state_or_shell(run)
    if format == "mermaid":     # architecture diagrams (TRD → flowchart + ER mermaid blocks)
        mmd = mappers.artifact_mermaid(st, artifact_id)
        if mmd is None:
            raise V1Error("ARTIFACT_NOT_FOUND", "No diagram for this artifact.", status=404)
        return ok(mmd)
    body = mappers.artifact_content(st, artifact_id)
    if body is None:
        raise V1Error("ARTIFACT_NOT_FOUND", "Artifact not available yet.", status=404)
    return ok(body)


@router.get("/artifacts/{artifact_id}/evidence-traces")
def artifact_traces(artifact_id: str, run: str = Query(...), user=Depends(current_user)):
    st = _state_or_shell(run)
    traces = mappers.evidence_traces(st, artifact_id)
    if traces is None:
        raise V1Error("ARTIFACT_NOT_FOUND", "Artifact not available yet.", status=404)
    return ok(traces)


@router.get("/artifacts/{artifact_id}/versions")
def artifact_versions(artifact_id: str, run: str = Query(...), user=Depends(current_user)):
    st = _state_or_shell(run)
    vs = mappers.versions(st, artifact_id)
    if vs is None:
        raise V1Error("ARTIFACT_NOT_FOUND", "Artifact not available yet.", status=404)
    return ok(vs)


def _state_or_shell(alias: str):
    """Return real StudioState, or a minimal running shell if the run exists but is fresh."""
    st = engine.state_for(alias)
    if st is not None:
        return st
    meta = engine.meta_for(alias)
    if meta is None:
        raise V1Error("RUN_NOT_FOUND", "Run ID does not exist.", status=404)
    from aps.state.models import StudioState
    return StudioState(idea=meta.get("idea", ""))
