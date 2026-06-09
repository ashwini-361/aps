"""Product Agent (P2). Consumes ResearchReturn, emits schema-valid PRD.
assemble_prd VALIDATES; it does not re-generate (ADR-0004)."""
from aps.state.models import ResearchReturn, PRD


def run_product(research: ResearchReturn) -> PRD:
    # tools: generate_personas, generate_user_stories, prioritize_features,
    #        define_mvp_scope, acceptance_criteria, assemble_prd
    raise NotImplementedError("P2: implement Product Agent")
