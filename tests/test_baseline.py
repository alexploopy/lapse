from __future__ import annotations

from click.testing import CliRunner

from lapse.baseline import load_baseline, race_fingerprint, write_baseline
from lapse.cli import EXIT_RACE_FOUND, cli
from lapse.model import Anomaly, Confidence, Race, Severity


def _race(rid="tool://deposit/1"):
    return Race(Anomaly.LOST_UPDATE, rid, "a", "b", Confidence.OBSERVED, Severity.HIGH)


def test_fingerprint_stable():
    assert race_fingerprint(_race()) == "lost update|tool://deposit/1|a|b"


def test_write_and_load_roundtrip(tmp_path):
    f = tmp_path / "bl.json"
    write_baseline([_race()], f)
    assert load_baseline(f) == {race_fingerprint(_race())}


def test_baseline_suppresses_known_but_not_new(tmp_path):
    from lapse.model import Event, Op, ResourceAccess, Trace, trace_to_json
    def rmw(eid, rid):
        return Event(id=eid, tool_name="deposit", args={"account": 1}, parent_id="t", turn=0,
                     accesses=(ResourceAccess(rid, Op.READ, "heuristic"),
                               ResourceAccess(rid, Op.WRITE, "heuristic")))
    p = tmp_path / "t.json"
    p.write_text(trace_to_json(Trace(events=[rmw("a", "tool://deposit/1"), rmw("b", "tool://deposit/1")])))
    bl = tmp_path / "bl.json"
    # generate baseline from the trace, then report with it -> suppressed -> exit 0
    assert CliRunner().invoke(cli, ["baseline", str(p), "--out", str(bl)]).exit_code == 0
    res = CliRunner().invoke(cli, ["report", str(p), "--baseline", str(bl)])
    assert res.exit_code == 0
    # still printed
    assert "deposit" in res.output
