from __future__ import annotations

from click.testing import CliRunner

from lapse.cli import cli


def test_run_minimize_prints_reduced_block(tmp_path):
    import pytest
    pytest.importorskip("langgraph")
    CliRunner().invoke(cli, ["init", str(tmp_path)])
    res = CliRunner().invoke(cli, ["run", str(tmp_path / "lapse_demo.py"),
                                   "--out", str(tmp_path / "t.json"), "--minimize"])
    assert "Minimized:" in res.output
    assert "calls" in res.output and "steps" in res.output
    assert "lost update" in res.output.lower()


def test_render_minimal_block_shape():
    from lapse.model import Event, Op, ResourceAccess, Trace
    from lapse.provoke.minimize import minimize_from_trace
    from lapse.report import render_minimal

    def _rmw(eid):
        return Event(id=eid, tool_name="deposit", args={"account": 1}, parent_id="t", turn=0,
                     accesses=(ResourceAccess("tool://deposit/1", Op.READ, "test"),
                               ResourceAccess("tool://deposit/1", Op.WRITE, "test")))
    mr = minimize_from_trace(Trace(events=[_rmw(f"e{i}") for i in range(5)]))
    out = render_minimal(mr)
    assert "Minimized:" in out and "5" in out and "2" in out and "tool://deposit/1" in out
