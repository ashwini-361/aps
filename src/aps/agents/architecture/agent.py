"""Architecture Agent (P2, thin-but-real). Consumes PRD, emits TRD with real OpenAPI."""
from aps.state.models import PRD, TRD


def run_architecture(prd: PRD) -> TRD:
    raise NotImplementedError("P2: implement (design_api_contract must emit valid OpenAPI)")
