from __future__ import annotations

import json

from click.testing import CliRunner

from lapse.cli import cli, EXIT_RACE_FOUND


def _write_trace(path, events):
    path.write_text(json.dumps({"events": events}))


def test_report_flags_double_write_and_exits_66(tmp_path):
    trace_file = tmp_path / "trace.json"
    _write_trace(
        trace_file,
        [
            {"id": "a", "tool_name": "charge_card", "args": {"customer_id": "c42"}, "parent_id": "turn"},
            {"id": "b", "tool_name": "charge_card", "args": {"customer_id": "c42"}, "parent_id": "turn"},
        ],
    )
    result = CliRunner().invoke(cli, ["report", str(trace_file)])
    assert "RACE DETECTED" in result.output
    assert result.exit_code == EXIT_RACE_FOUND


def test_report_clean_trace_exits_zero(tmp_path):
    trace_file = tmp_path / "trace.json"
    _write_trace(
        trace_file,
        [{"id": "a", "tool_name": "get_balance", "args": {"customer_id": "c42"}, "parent_id": "turn"}],
    )
    result = CliRunner().invoke(cli, ["report", str(trace_file)])
    assert "No races detected." in result.output
    assert result.exit_code == 0
