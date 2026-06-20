from __future__ import annotations

import json

from click.testing import CliRunner

from lapse.cli import EXIT_RACE_FOUND
from evaluation.cli import cli


def test_cli_eval_run_curated_writes_scorecard(tmp_path):
    out = tmp_path / "scorecard.json"
    res = CliRunner().invoke(cli, ["run", "--tier", "curated",
                                   "--judge", "off", "--out", str(out)])
    assert res.exit_code == 0, res.output
    data = json.loads(out.read_text())
    assert "objective" in data and data["objective"]["support"] > 0


def test_cli_eval_run_trips_threshold_gate(tmp_path):
    res = CliRunner().invoke(cli, ["run", "--tier", "curated",
                                   "--judge", "off", "--min-f1", "1.01"])
    assert res.exit_code == EXIT_RACE_FOUND


def test_cli_eval_run_sim_tier(tmp_path):
    import json
    from click.testing import CliRunner
    from evaluation.cli import cli
    out = tmp_path / "sim.json"
    res = CliRunner().invoke(cli, ["run", "--tier", "sim", "--judge", "off", "--out", str(out)])
    assert res.exit_code == 0, res.output
    data = json.loads(out.read_text())
    assert data["sim"]["missed_harm"] == 0
