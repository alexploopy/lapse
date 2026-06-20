from __future__ import annotations

from lapse.model import DEFAULT_AGENT_ID, ROOT_PARENT_ID, Event, Trace


def test_identity_constant_values_unchanged():
    assert ROOT_PARENT_ID == "root"
    assert DEFAULT_AGENT_ID == "main"


def test_event_default_agent_id_uses_constant():
    assert Event(id="e", tool_name="t").agent_id == DEFAULT_AGENT_ID


def test_mcp_records_root_parent():
    from lapse.mcp import record_tool_call

    ev = record_tool_call(Trace(), "charge", {"id": 1})
    assert ev.parent_id == ROOT_PARENT_ID


def test_report_where_falls_back_to_root_constant():
    from lapse.report import _where

    assert _where(Event(id="e", tool_name="t")) == ROOT_PARENT_ID
