"""Fixture Research return so the orchestrator + API + frontend work on Day 1."""
from aps.state.models import ResearchReturn, Competitor, PainPoint, Evidence, Severity


def stub_research(idea: str) -> ResearchReturn:
    ev = Evidence(source="github", url="https://github.com/example/issues/1",
                  title="ATS rejects valid resumes", snippet="parser drops PDFs...")
    return ResearchReturn(
        idea=idea, market_size="~$3B ATS market, growing",
        competitors=[Competitor(name="ExampleATS", features=["keyword match"])],
        pain_points=[PainPoint(text="ATS rejects qualified candidates",
                               severity=Severity.HIGH, source_evidence=[ev])],
        evidence=[ev],
    )
