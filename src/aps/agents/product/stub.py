"""Fixture PRD so the Research→Product handoff demonstrably works before run_product
is implemented. P2 deletes this once assemble_prd is real."""
from aps.state.models import ResearchReturn, PRD, Persona, Feature


def stub_prd(research: ResearchReturn) -> PRD:
    reqs = [f"Address: {p.text}" for p in research.pain_points] or ["TODO requirement"]
    return PRD(
        idea=research.idea,
        personas=[Persona(name="Primary User", role="target", goals=["solve pain"],
                          frustrations=[p.text for p in research.pain_points[:2]])],
        features=[Feature(title="Core feature", description="derived from pain points",
                          priority="High")],
        mvp_scope="Smallest slice that resolves the top pain point.",
        requirements=reqs,
        sources=research.evidence,
    )
