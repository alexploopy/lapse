from __future__ import annotations

from lapse.decorators import clear_footprints, writes
from lapse.diagnostics import declared_template_warnings
from lapse.model import Event, Trace
from lapse.report import render_report


def test_missing_template_key_warns():
    clear_footprints()
    try:
        @writes("db://orders/{id}")
        def update_order(order_id):  # arg is order_id, template expects {id}
            return order_id

        trace = Trace(events=[Event(id="e", tool_name="update_order", args={"order_id": 7})])
        warns = declared_template_warnings(trace)
        assert warns and "id" in warns[0] and "update_order" in warns[0]
    finally:
        clear_footprints()


def test_matching_template_key_does_not_warn():
    clear_footprints()
    try:
        @writes("db://orders/{id}")
        def update_order(id):
            return id

        trace = Trace(events=[Event(id="e", tool_name="update_order", args={"id": 7})])
        assert declared_template_warnings(trace) == []
    finally:
        clear_footprints()


def test_render_report_surfaces_template_warning():
    clear_footprints()
    try:
        @writes("db://orders/{id}")
        def update_order(order_id):
            return order_id

        trace = Trace(events=[Event(id="e", tool_name="update_order", args={"order_id": 7})])
        out = render_report([], trace)
        assert "Resolution warnings:" in out and "update_order" in out
    finally:
        clear_footprints()
