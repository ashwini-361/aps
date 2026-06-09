"""Presentation Agent (P2, thin). Consumes all artifacts, emits PitchPackage."""
from aps.state.models import StudioState, PitchPackage


def run_presentation(state: StudioState) -> PitchPackage:
    raise NotImplementedError("P2: implement Presentation Agent")
