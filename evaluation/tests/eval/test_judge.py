from __future__ import annotations

import json

from evaluation.judge import CerebrasJudge, calibrate
from evaluation.scenario import Label, Scenario, ScenarioSpec


class _FakeJudge(CerebrasJudge):
    def __init__(self, payload):
        super().__init__(api_key="x", k=1)
        self._payload = payload

    def _complete(self, prompt: str) -> str:
        return self._payload


def test_score_actionability_parses_and_medians():
    j = _FakeJudge(json.dumps({"score": 0.75, "rationale": "names resource + fix"}))
    s = j.score_actionability("RACE DETECTED ... Suggested fix: ...")
    assert s.score == 0.75 and "fix" in s.rationale


def test_opine_racy_maps_verdict():
    j = _FakeJudge(json.dumps({"verdict": "racy", "rationale": "two concurrent writes"}))
    assert j.opine_racy("report", "summary") is Label.RACY


def test_calibration_agreement_against_ground_truth():
    # judge always says "racy"; agreement = fraction of scenarios truly RACY
    j = _FakeJudge(json.dumps({"verdict": "racy", "rationale": "x"}))
    scs = [
        Scenario(ScenarioSpec(id="r", backend="sqlite", pattern="write_write")),            # RACY
        Scenario(ScenarioSpec(id="s", backend="sqlite", pattern="write_write", locked=True)),# SAFE
    ]
    cal = calibrate(scs, j)
    assert cal["n"] == 2 and cal["agreement"] == 0.5
