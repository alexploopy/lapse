from __future__ import annotations

import json
from pathlib import Path

from lapse.model import Confidence, Race, Severity

_SEVERITY_RANK = {Severity.LOW: 0, Severity.MEDIUM: 1, Severity.HIGH: 2}
_CONFIDENCE_RANK = {Confidence.OBSERVED: 0, Confidence.POTENTIAL: 1, Confidence.PROVOKED: 2}
_FAIL_ON_RANK = {"none": 99, "low": 0, "medium": 1, "high": 2}
_CONF_FLOOR_RANK = {"observed": 0, "potential": 1, "provoked": 2}


def write_baseline(races: list[Race], path) -> None:
    """Persist a baseline JSON from a list of races."""
    fps = sorted({race_fingerprint(r) for r in races})
    Path(path).write_text(json.dumps({"version": "lapseRace/v1", "fingerprints": fps}, indent=2))


def load_baseline(path) -> set[str]:
    """Load a baseline JSON and return the set of fingerprints. Returns empty set if path is None."""
    if not path:
        return set()
    data = json.loads(Path(path).read_text())
    return set(data.get("fingerprints", []))


def race_fingerprint(race: Race) -> str:
    """Stable id for a race (matches the SARIF lapseRace/v1 partial fingerprint)."""
    return f"{race.anomaly.value}|{race.resource_id}|{race.event_a_id}|{race.event_b_id}"


def gate(races: list[Race], *, fail_on: str = "low", min_confidence: str = "observed",
         baseline: "set[str] | None" = None) -> list[Race]:
    """Return the races that should FAIL the build: confidence >= floor, severity
    >= fail_on threshold, and not in the baseline. `fail_on='none'` => []."""
    sev_threshold = _FAIL_ON_RANK.get(fail_on, 0)
    conf_floor = _CONF_FLOOR_RANK.get(min_confidence, 0)
    baseline = baseline or set()
    out = []
    for r in races:
        if race_fingerprint(r) in baseline:
            continue
        if _CONFIDENCE_RANK.get(r.confidence, 0) < conf_floor:
            continue
        if _SEVERITY_RANK.get(r.severity, 0) < sev_threshold:
            continue
        out.append(r)
    return out
