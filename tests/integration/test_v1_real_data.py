"""The /v1 endpoints that were wired from MOCK → REAL backend data.

evidence-graph now shows real pain text + real source→pain edges; system/models lists the
real provider/model catalog with live availability; /v1/models exposes the selector catalog;
and POST /v1/runs accepts a per-run model/provider.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from aps.api.main import app
from aps.api import main as main_mod
from aps.api.v1 import idmap
from aps.state.models import (
    StudioState, RunStatus, ResearchReturn, PRD, Competitor, PainPoint, Feature, Evidence, Severity,
)

client = TestClient(app)


@pytest.fixture
def auth():
    r = client.post("/v1/auth/login", json={"email": "operator@aps.io", "password": "demo1234"})
    return {"Authorization": f"Bearer {r.json()['data']['token']}"}


def _seed() -> str:
    ev = [Evidence(source="github", url="https://g/1", title="bug",
                   snippet="the resume parser drops valid pdfs"),
          Evidence(source="reddit", url="https://r/2", title="rant",
                   snippet="ranking misses good candidates")]
    research = ResearchReturn(
        idea="AI resume screening", evidence=ev,
        competitors=[Competitor(name="Acme", features=["x"])],
        pain_points=[PainPoint(text="Parser drops valid PDF resumes", severity=Severity.HIGH,
                               source_evidence=ev)])
    prd = PRD(idea="AI resume screening",
              features=[Feature(title="Reliable PDF parsing", description="x", priority="Must")],
              sources=ev)
    st = StudioState(idea="AI resume screening", status=RunStatus.COMPLETE,
                     research=research, prd=prd)
    main_mod._STATES["run_real01"] = st
    main_mod._RUNS["run_real01"] = {"run_id": "run_real01", "idea": st.idea,
                                    "status": "complete", "artifacts": ["research", "prd"]}
    return idmap.alias_for("run_real01")


def test_evidence_graph_uses_real_pain_text_and_edges(auth):
    g = client.get(f"/v1/runs/{_seed()}/evidence-graph", headers=auth).json()["data"]
    pains = [n for n in g["nodes"] if n["type"] == "pain"]
    assert pains and "parser drops valid pdf" in pains[0]["label"].lower()   # REAL pain text
    assert not pains[0]["label"].startswith("Pain #")
    ids = {n["id"] for n in g["nodes"]}
    assert all(a in ids and b in ids for a, b in g["edges"])
    # the pain's github+reddit evidence → real source→pain edges
    assert ["github", "pain1"] in g["edges"] and ["reddit", "pain1"] in g["edges"]
    # the requirement node is labeled from the real PRD feature
    assert any(n["id"] == "req1" and "Reliable" in n["label"] for n in g["nodes"])


def test_system_models_are_real_catalog(auth):
    rows = client.get("/v1/system/models", headers=auth).json()["data"]
    assert len(rows) == 4 and sum(1 for m in rows if m["primary"]) == 1
    provs = {m["provider"] for m in rows}
    assert provs & {"NVIDIA NIM", "Google Gemini"}          # real providers, not Claude/GPT-4o
    assert all(isinstance(m["available"], bool) for m in rows)


def test_v1_models_catalog_endpoint(auth):
    d = client.get("/v1/models", headers=auth).json()["data"]
    assert "providers" in d and "default" in d
    assert d["default"]["provider"] in {"gemini", "nim"}


def test_start_run_accepts_model_and_provider(auth):
    r = client.post("/v1/runs", json={"prompt": "an idea", "provider": "gemini",
                                      "model": "gemini-2.0-flash"}, headers=auth)
    assert r.status_code == 201 and r.json()["data"]["runId"].startswith("RUN_")
