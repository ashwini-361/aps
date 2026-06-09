"""In-process pub/sub for run lifecycle Events.

The orchestrator publishes Events synchronously (it runs in a plain function / worker
thread, often with no event loop). Each run keeps a **history** so a late SSE subscriber
still gets the whole story via replay, and the CLI can read the full trace after the run.
Async subscribers (the API SSE endpoint) can also poll `history()` — which is what
`api/main.py` does, keeping it thread-safe across the worker thread and the event loop.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict

from aps.state.models import Event


class EventBus:
    def __init__(self) -> None:
        self._history: dict[str, list[Event]] = defaultdict(list)
        self._subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)

    # ── producer side (sync; safe with or without a running loop) ──────────────
    def publish(self, run_id: str, event: Event) -> None:
        self._history[run_id].append(event)
        for q in list(self._subscribers[run_id]):
            try:
                q.put_nowait(event)
            except Exception:
                pass  # a slow/closed subscriber must never break the run

    # ── consumer side ─────────────────────────────────────────────────────────
    def history(self, run_id: str) -> list[Event]:
        return list(self._history[run_id])

    def is_complete(self, run_id: str) -> bool:
        return any(e.type in ("run_complete", "run_failed") for e in self._history[run_id])

    def subscribe(self, run_id: str) -> asyncio.Queue:
        """Return a queue pre-loaded with the run's history so far, then live events."""
        q: asyncio.Queue = asyncio.Queue()
        for ev in self._history[run_id]:
            q.put_nowait(ev)
        self._subscribers[run_id].append(q)
        return q

    def unsubscribe(self, run_id: str, q: asyncio.Queue) -> None:
        if q in self._subscribers[run_id]:
            self._subscribers[run_id].remove(q)
