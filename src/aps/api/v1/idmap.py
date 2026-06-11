"""RUN_NNNN ⇄ backend run_id aliasing (docs uses "RUN_0042"; the engine uses "run_a1b2c3").

In-memory, per-process. v1's POST /runs starts a real orchestrator run, gets its backend id,
and registers a "RUN_NNNN" alias. Runs created via the legacy root API (or loaded from disk)
are given aliases lazily on first listing, so they still appear on the /v1 dashboard.
"""
from __future__ import annotations

import itertools

_seq = itertools.count(1)
_alias_to_backend: dict[str, str] = {}
_backend_to_alias: dict[str, str] = {}


def alias_for(backend_id: str) -> str:
    """Stable RUN_NNNN for a backend run id, minting one on first sight."""
    existing = _backend_to_alias.get(backend_id)
    if existing:
        return existing
    alias = f"RUN_{next(_seq):04d}"
    _alias_to_backend[alias] = backend_id
    _backend_to_alias[backend_id] = alias
    return alias


def backend_id(alias: str) -> str | None:
    return _alias_to_backend.get(alias)


def known_alias(alias: str) -> bool:
    return alias in _alias_to_backend
