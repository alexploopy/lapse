# tests/test_cli_run.py
from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from lapse.cli import cli, EXIT_RACE_FOUND


def test_init_then_run_finds_a_race(tmp_path):
    pytest.importorskip("langgraph")
    runner = CliRunner()
    # scaffold the demo
    res_init = runner.invoke(cli, ["init", str(tmp_path)])
    assert res_init.exit_code == 0, res_init.output
    demo = tmp_path / "lapse_demo.py"
    assert demo.exists()

    # run it: the demo's two concurrent same-account deposits are a race
    out = tmp_path / "trace.json"
    res_run = runner.invoke(cli, ["run", str(demo), "--out", str(out)])
    assert res_run.exit_code == EXIT_RACE_FOUND, res_run.output          # race found
    assert "RACE DETECTED" in res_run.output
    assert out.exists()                                     # trace persisted


def test_run_missing_langchain_message(monkeypatch, tmp_path):
    # a script that imports nothing special still runs; assert run persists a trace
    script = tmp_path / "noop.py"
    script.write_text("x = 1\n")
    out = tmp_path / "t.json"
    res = CliRunner().invoke(cli, ["run", str(script), "--out", str(out)])
    # no tool calls -> no race -> exit 0, empty trace persisted
    assert res.exit_code == 0, res.output
    assert out.exists()


def test_two_runs_in_one_process_do_not_leak(tmp_path):
    import pytest
    pytest.importorskip("langgraph")
    from lapse.cli import cli, EXIT_RACE_FOUND
    from click.testing import CliRunner
    runner = CliRunner()
    runner.invoke(cli, ["init", str(tmp_path)])
    demo = tmp_path / "lapse_demo.py"
    # first run finds the race
    r1 = runner.invoke(cli, ["run", str(demo), "--out", str(tmp_path / "t1.json")])
    assert r1.exit_code == EXIT_RACE_FOUND, r1.output
    # a second run on a no-tool script must NOT inherit stale captures/footprints
    noop = tmp_path / "noop.py"; noop.write_text("x = 1\n")
    r2 = runner.invoke(cli, ["run", str(noop), "--out", str(tmp_path / "t2.json")])
    assert r2.exit_code == 0, r2.output            # clean: no leaked race
    assert "RACE DETECTED" not in r2.output


def test_run_then_provoke_saved_trace_reproduces(tmp_path):
    pytest.importorskip("langgraph")
    runner = CliRunner()
    runner.invoke(cli, ["init", str(tmp_path)])
    demo = tmp_path / "lapse_demo.py"
    saved = tmp_path / "trace.json"
    r = runner.invoke(cli, ["run", str(demo), "--out", str(saved)])
    assert r.exit_code == EXIT_RACE_FOUND, r.output
    # the SAVED trace must be self-contained: a fresh provoke reproduces the race
    p = runner.invoke(cli, ["provoke", str(saved)])
    assert p.exit_code == EXIT_RACE_FOUND, p.output
    assert "RACE DETECTED" in p.output
