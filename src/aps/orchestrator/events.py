"""In-process pub/sub. Orchestrator publishes Events; API subscribes per run (SSE)."""
from __future__ import annotations
import asyncio
from collections import defaultdict
from aps.state.models import Event


class EventBus:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue]] = defaultdict(list)

    def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._queues[run_id].append(q)
        return q

    async def publish(self, run_id: str, event: Event) -> None:
        for q in self._queues[run_id]:
            await q.put(event)
