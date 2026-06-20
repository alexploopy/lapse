from __future__ import annotations

import pytest

from lapse.detect import detect
from lapse.model import Trace
from lapse.report import render_report
from lapse.resolve import resolve_trace


def assert_no_races(trace: Trace, allow: "set[str] | None" = None) -> None:
    """Fail the test if Lapse detects any side-effect races in `trace`.

    `allow` is an optional set of accepted-race identifiers: a race is ignored
    if its anomaly value (e.g. "write-write") OR its resource_id is in `allow`.
    """
    resolve_trace(trace)
    allowed = allow or set()
    races = [
        r for r in detect(trace)
        if r.anomaly.value not in allowed and r.resource_id not in allowed
    ]
    if races:
        raise AssertionError(
            f"Lapse detected {len(races)} race(s):\n{render_report(races, trace)}"
        )


@pytest.fixture
def lapse_capture(request):
    """Capture tool calls from any LangGraph/LangChain run in the test body.

    If the test is decorated with ``@pytest.mark.lapse_known_race("id1", "id2", ...)``,
    those identifiers (anomaly values or resource_ids) are collected into
    ``handler.allow`` so that ``assert_no_races(trace, allow=handler.allow)``
    automatically ignores those known races.

    Usage:
        @pytest.mark.lapse_known_race("tool://deposit/1")
        def test_agent(lapse_capture):
            my_agent.invoke(...)
            assert_no_races(lapse_capture.build_trace(), allow=lapse_capture.allow)
    """
    from lapse.capture import capture

    allow: set[str] = set()
    for marker in request.node.iter_markers("lapse_known_race"):
        allow.update(marker.args)

    with capture() as handler:
        handler.allow = allow
        yield handler


def pytest_configure(config) -> None:
    config.addinivalue_line(
        "markers",
        "lapse_known_race: mark a test as exercising a known, accepted Lapse race.",
    )
