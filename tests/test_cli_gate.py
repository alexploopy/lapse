from __future__ import annotations

from click.testing import CliRunner

from lapse.baseline import gate
from lapse.cli import EXIT_RACE_FOUND, cli
from lapse.model import Anomaly, Confidence, Race, Severity


def _race(sev, conf=Confidence.OBSERVED):
    return Race(Anomaly.WRITE_WRITE, "tool://x/1", "a", "b", conf, sev)


def test_gate_severity_floor():
    races = [_race(Severity.MEDIUM)]
    assert gate(races, fail_on="high") == []          # medium < high -> no fail
    assert gate(races, fail_on="low") == races        # default-ish -> fails
    assert gate([_race(Severity.HIGH)], fail_on="high") != []


def test_gate_none_never_fails():
    assert gate([_race(Severity.HIGH)], fail_on="none") == []


def test_gate_confidence_floor():
    obs = [_race(Severity.HIGH, Confidence.OBSERVED)]
    assert gate(obs, min_confidence="provoked") == []  # observed < provoked
    prov = [_race(Severity.HIGH, Confidence.PROVOKED)]
    assert gate(prov, min_confidence="provoked") == prov


def test_report_fail_on_high_passes_on_medium(tmp_path):
    # build a trace whose detected race is MEDIUM (two inferred-default writes)
    import json
    from lapse.model import Event, Op, ResourceAccess, Trace, trace_to_json
    def w(eid):
        return Event(id=eid, tool_name="frob", args={}, parent_id="t", turn=0,
                     accesses=(ResourceAccess("tool://frob/1", Op.WRITE, "default"),))
    p = tmp_path / "t.json"
    p.write_text(trace_to_json(Trace(events=[w("a"), w("b")])))
    r_low = CliRunner().invoke(cli, ["report", str(p), "--fail-on", "low"])
    r_high = CliRunner().invoke(cli, ["report", str(p), "--fail-on", "high"])
    assert r_low.exit_code == EXIT_RACE_FOUND      # default-ish: medium fails
    assert r_high.exit_code == 0                   # medium does not meet high gate
    assert "frob" in r_high.output                 # still printed (transparency)


def test_report_default_preserves_any_race_fails(tmp_path):
    import json
    from lapse.model import Event, Op, ResourceAccess, Trace, trace_to_json
    def rmw(eid):
        return Event(id=eid, tool_name="deposit", args={"account": 1}, parent_id="t", turn=0,
                     accesses=(ResourceAccess("tool://deposit/1", Op.READ, "heuristic"),
                               ResourceAccess("tool://deposit/1", Op.WRITE, "heuristic")))
    p = tmp_path / "t.json"
    p.write_text(trace_to_json(Trace(events=[rmw("a"), rmw("b")])))
    assert CliRunner().invoke(cli, ["report", str(p)]).exit_code == EXIT_RACE_FOUND
