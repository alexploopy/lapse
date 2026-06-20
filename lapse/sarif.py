from __future__ import annotations

from lapse import __version__
from lapse.baseline import race_fingerprint
from lapse.model import Race, Severity, Trace

_SARIF_VERSION = "2.1.0"
_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/"
    f"sarif-schema-{_SARIF_VERSION}.json"
)
_SEVERITY_TO_LEVEL = {
    Severity.HIGH: "error",
    Severity.MEDIUM: "warning",
    Severity.LOW: "note",
}


def _message(race: Race) -> str:
    return (
        f"{race.anomaly.value} race on {race.resource_id} "
        f"between tool calls {race.event_a_id} and {race.event_b_id} "
        f"(confidence: {race.confidence.value})"
    )


def to_sarif(races: list[Race], trace: Trace, trace_uri: str = "trace.json") -> dict:
    """Render races as a SARIF 2.1.0 log (code-scanning compatible)."""
    rule_ids = sorted({r.anomaly.value for r in races})
    rules = [
        {"id": rid, "name": rid.replace(" ", "_"),
         "shortDescription": {"text": f"Agent side-effect {rid} race"}}
        for rid in rule_ids
    ]
    results = [
        {
            "ruleId": r.anomaly.value,
            "level": _SEVERITY_TO_LEVEL.get(r.severity, "error"),
            "message": {"text": _message(r)},
            "locations": [
                {
                    "physicalLocation": {"artifactLocation": {"uri": trace_uri}},
                    "logicalLocations": [
                        {"fullyQualifiedName": r.resource_id, "kind": "resource"}
                    ],
                }
            ],
            "partialFingerprints": {
                "lapseRace/v1": race_fingerprint(r)
            },
            "properties": {
                "resource_id": r.resource_id,
                "event_a_id": r.event_a_id,
                "event_b_id": r.event_b_id,
                "confidence": r.confidence.value,
                "severity": r.severity.value,
            },
        }
        for r in races
    ]
    return {
        "version": _SARIF_VERSION,
        "$schema": _SCHEMA,
        "runs": [
            {
                "tool": {"driver": {"name": "lapse", "version": __version__,
                                    "informationUri": "https://github.com/lapse-tools/lapse",
                                    "rules": rules}},
                "results": results,
            }
        ],
    }
