from __future__ import annotations

import json

from evaluation.scorecard import Scorecard, UsabilityReport
from evaluation.scorer import ObjectiveScore


def _score():
    return ObjectiveScore(precision=1.0, recall=0.8, f1=0.888, tp=4, fp=0, fn=1, tn=5,
                          support=10, by_backend={"sqlite": {"f1": 1.0}}, by_anomaly={})


def test_json_round_trips_objective():
    sc = Scorecard(objective=_score())
    data = json.loads(sc.to_json())
    assert data["objective"]["precision"] == 1.0
    assert data["objective"]["fn"] == 1


def test_markdown_contains_key_numbers():
    md = Scorecard(objective=_score()).to_markdown()
    assert "Precision" in md and "0.8" in md


def test_html_is_escaped_and_well_formed():
    sc = Scorecard(objective=_score(),
                   actionability={"mean": 0.9, "n": 3, "note": "<script>"})
    html = sc.to_html()
    assert "<!doctype html>" in html
    assert "<script>" not in html  # escaped


def test_usability_section_serialized():
    sc = Scorecard(objective=_score(), usability=UsabilityReport(loc_to_capture={"langgraph": 4}))
    assert json.loads(sc.to_json())["usability"]["loc_to_capture"]["langgraph"] == 4


def test_html_renders_judge_calibration_escaped():
    o = ObjectiveScore(precision=1.0, recall=1.0, f1=1.0, tp=1, fp=0, fn=0, tn=1,
                       support=2, by_backend={}, by_anomaly={})
    sc = Scorecard(objective=o, judge_calibration={"agreement": "<b>0.9</b>", "n": 5})
    html = sc.to_html()
    assert "Judge calibration" in html
    assert "<b>0.9</b>" not in html   # escaped
    assert "&lt;b&gt;0.9&lt;/b&gt;" in html


def test_sim_section_serialized():
    import json
    from evaluation.scorecard import Scorecard
    from evaluation.scorer import ObjectiveScore
    o = ObjectiveScore(1.0, 1.0, 1.0, 1, 0, 0, 1, 2, {}, {})
    sc = Scorecard(objective=o, sim={"missed_harm": 0, "f1": 1.0})
    assert json.loads(sc.to_json())["sim"]["missed_harm"] == 0
    assert "missed_harm" in sc.to_markdown()
