"""CLI: python -m aps.orchestrator.run "Build an AI SaaS for resume screening" """
from __future__ import annotations
import sys, asyncio
from aps.orchestrator.events import EventBus
from aps.orchestrator.graph import run_sync


def main() -> None:
    idea = sys.argv[1] if len(sys.argv) > 1 else "Build an AI SaaS for resume screening"
    bus = EventBus()
    state = run_sync(idea, bus)
    print(state.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
