from __future__ import annotations

import json

from click.testing import CliRunner

from lapse.cli import cli, EXIT_RACE_FOUND

_TRACE = {"events": [
    {"id": "a", "tool_name": "charge_card", "args": {"customer_id": "c1"}, "parent_id": "turn"},
    {"id": "b", "tool_name": "charge_card", "args": {"customer_id": "c1"}, "parent_id": "turn"},
]}


def _write(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps(_TRACE))
    return str(p)


def test_format_json(tmp_path):
    r = CliRunner().invoke(cli, ["report", _write(tmp_path), "--format", "json"])
    data = json.loads(r.output)
    assert isinstance(data, list) and data and "anomaly" in data[0]
    assert r.exit_code == EXIT_RACE_FOUND


def test_format_sarif(tmp_path):
    r = CliRunner().invoke(cli, ["report", _write(tmp_path), "--format", "sarif"])
    log = json.loads(r.output)
    assert log["version"] == "2.1.0"
    assert r.exit_code == EXIT_RACE_FOUND


def test_format_html(tmp_path):
    r = CliRunner().invoke(cli, ["report", _write(tmp_path), "--format", "html"])
    assert r.output.lstrip().lower().startswith("<!doctype html>")
    assert r.exit_code == EXIT_RACE_FOUND


def test_format_text_default(tmp_path):
    r = CliRunner().invoke(cli, ["report", _write(tmp_path)])
    assert "RACE DETECTED" in r.output
    assert r.exit_code == EXIT_RACE_FOUND
