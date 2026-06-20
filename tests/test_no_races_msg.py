from __future__ import annotations

from lapse.model import Event, Op, ResourceAccess, Trace
from lapse.report import NO_RACES_MSG, render_report
from lapse.report_html import render_html


def _trace_with_events() -> Trace:
    ev = Event(
        id="a",
        tool_name="write_file",
        args={"path": "/tmp/x"},
        accesses=(ResourceAccess("/tmp/x", Op.WRITE, "test"),),
    )
    return Trace(events=[ev])


def test_value_unchanged():
    assert NO_RACES_MSG == "No races detected."


def test_text_empty_state_uses_constant():
    assert render_report([], _trace_with_events()) == NO_RACES_MSG


def test_html_empty_state_uses_constant():
    assert NO_RACES_MSG in render_html([], Trace())
