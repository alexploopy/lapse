from __future__ import annotations

from evaluation.scenario import Scenario, ScenarioSpec


def _pair(base_id: str, backend: str, pattern: str) -> list[ScenarioSpec]:
    """A racy scenario and its safe twin (fixed by lock or idempotency key)."""
    racy = ScenarioSpec(id=f"{base_id}-racy", backend=backend, pattern=pattern)
    if pattern == "retry":
        safe = ScenarioSpec(id=f"{base_id}-safe", backend=backend, pattern=pattern,
                            idempotency_key="idem-key")
    else:
        safe = ScenarioSpec(id=f"{base_id}-safe", backend=backend, pattern=pattern,
                            locked=True)
    return [racy, safe]


_SPECS: list[ScenarioSpec] = [
    *_pair("sqlite-ww", "sqlite", "write_write"),
    *_pair("sqlite-lu", "sqlite", "lost_update"),
    *_pair("http-ww", "http", "write_write"),
    *_pair("http-retry", "http", "retry"),
    *_pair("file-ww", "file", "write_write"),
    *_pair("file-lu", "file", "lost_update"),
]


def curated_scenarios() -> list[Scenario]:
    return [Scenario(spec, tier="curated") for spec in _SPECS]
