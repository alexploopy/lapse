from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from click.testing import CliRunner

from lapse.cli import EXIT_RACE_FOUND, cli


def test_run_reproduce_hint_has_real_seed_not_placeholder(tmp_path):
    pytest.importorskip("langgraph")
    CliRunner().invoke(cli, ["init", str(tmp_path)])
    out = tmp_path / "t.json"
    res = CliRunner().invoke(cli, ["run", str(tmp_path / "lapse_demo.py"), "--out", str(out)])
    assert res.exit_code == EXIT_RACE_FOUND, res.output
    assert "--seed <seed>" not in res.output and "--seed {seed}" not in res.output
    # the headline reproduce command carries a concrete integer seed
    import re
    assert re.search(r"lapse replay .* --seed \d+", res.output), res.output


def test_run_warns_on_empty_capture(tmp_path):
    script = tmp_path / "noop.py"
    script.write_text("x = 1\n")
    res = CliRunner().invoke(cli, ["run", str(script), "--out", str(tmp_path / "t.json")])
    assert res.exit_code == 0, res.output
    assert "0 tool calls" in res.output


def test_python_dash_m_lapse_works():
    r = subprocess.run([sys.executable, "-m", "lapse", "--help"], capture_output=True, text=True)
    assert r.returncode == 0
    assert "Usage" in r.stdout or "Usage" in r.stderr


def test_demo_provoke_hint_embeds_real_seed():
    from lapse.cli import cli
    from click.testing import CliRunner
    res = CliRunner().invoke(cli, ["provoke", "--demo", "lost-update", "--seeds", "50"])
    assert res.exit_code == EXIT_RACE_FOUND, res.output
    import re
    assert re.search(r"lapse provoke --demo lost-update --seed \d+", res.output), res.output
    assert "--seed {seed}" not in res.output


def test_provoke_single_seed_is_deterministic():
    from lapse.cli import cli
    from click.testing import CliRunner
    a = CliRunner().invoke(cli, ["provoke", "--demo", "lost-update", "--seed", "2"])
    b = CliRunner().invoke(cli, ["provoke", "--demo", "lost-update", "--seed", "2"])
    assert a.exit_code == b.exit_code and a.output == b.output


def test_empty_trace_report_is_honest(tmp_path):
    from lapse.model import Trace
    from lapse.report import render_report
    out = render_report([], Trace(events=[]))
    assert "No tool calls were captured" in out


def test_langgraph_extra_declared():
    data = tomllib.loads(Path("pyproject.toml").read_text())
    extras = data["project"]["optional-dependencies"]
    assert "langgraph" in extras
    joined = " ".join(extras["langgraph"])
    assert "langgraph" in joined and "langchain-core" in joined
