from __future__ import annotations

from click.testing import CliRunner

from lapse.cli import cli, EXIT_RACE_FOUND


def test_provoke_demo_finds_race_and_exits_66():
    result = CliRunner().invoke(cli, ["provoke", "--demo", "lost-update", "--seeds", "40"])
    assert "RACE DETECTED" in result.output
    assert "PROVOKED" in result.output
    assert "schedule=" in result.output  # the minimal reproduction schedule
    assert result.exit_code == EXIT_RACE_FOUND


def test_provoke_unknown_demo_errors():
    result = CliRunner().invoke(cli, ["provoke", "--demo", "nope"])
    assert result.exit_code != 0
