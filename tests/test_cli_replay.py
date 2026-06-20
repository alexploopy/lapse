from __future__ import annotations

from click.testing import CliRunner

from lapse.cli import EXIT_RACE_FOUND, cli
from lapse.model import Event, Op, ResourceAccess, Trace, trace_to_json


def _racy_trace_json():
    def ev(i):
        return Event(id=i, tool_name="deposit", parent_id="turn", turn=0,
                     accesses=(ResourceAccess("db://acct/1", Op.READ, "test"),
                               ResourceAccess("db://acct/1", Op.WRITE, "test")))
    return trace_to_json(Trace(events=[ev("a"), ev("b")]))


def test_provoke_a_captured_trace(tmp_path):
    t = tmp_path / "trace.json"
    t.write_text(_racy_trace_json())
    res = CliRunner().invoke(cli, ["provoke", str(t)])
    assert res.exit_code == EXIT_RACE_FOUND, res.output
    assert "RACE DETECTED" in res.output


def test_replay_seed_is_deterministic(tmp_path):
    t = tmp_path / "trace.json"
    t.write_text(_racy_trace_json())
    a = CliRunner().invoke(cli, ["replay", str(t), "--seed", "7"])
    b = CliRunner().invoke(cli, ["replay", str(t), "--seed", "7"])
    assert a.exit_code == b.exit_code
    assert a.output == b.output                  # same seed -> identical output
