from __future__ import annotations

from click.testing import CliRunner

from lapse.cli import EXIT_RACE_FOUND
from evaluation.cli import cli


def test_eval_help_text_is_built_from_constant():
    res = CliRunner().invoke(cli, ["run", "--help"])
    assert f"Exit {EXIT_RACE_FOUND}" in res.output


def test_min_f1_gate_uses_exit_race_found():
    res = CliRunner().invoke(cli, ["run", "--tier", "curated",
                                   "--judge", "off", "--min-f1", "1.01"])
    assert res.exit_code == EXIT_RACE_FOUND
