from __future__ import annotations

import subprocess
import sys


def test_import_lapse_is_agents_free():
    """Product invariant: top-level `lapse` (and lapse.cli) must not pull in the
    optional `agents` SDK at import time."""
    code = (
        "import lapse, lapse.cli, sys; "
        "assert 'agents' not in sys.modules, "
        "repr([m for m in sys.modules if m == 'agents' or m.startswith('agents.')]); "
        "print('ok')"
    )
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_capture_block_exposes_recorder_handler():
    from lapse.capture import capture

    with capture() as handler:
        assert hasattr(handler, "build_trace")
    # empty block -> empty trace
    assert handler.build_trace().events == []


def test_openai_processor_records_into_active_capture():
    """Simulate the SDK calling our globally-registered processor during a capture block."""
    from lapse import capture as cap

    with cap.capture() as handler:
        proc = cap._active_openai_processor()  # ContextVar-scoped processor
        assert proc is not None

        class _FnData:
            type = "function"
            name = "deposit"
            input = '{"account": 1, "amount": 5}'
            output = "ok"

        class _Span:
            span_id = "s1"
            parent_id = "t1"
            span_data = _FnData()
            error = None

        proc.on_span_start(_Span())
        proc.on_span_end(_Span())

    assert [e.tool_name for e in handler.build_trace().events] == ["deposit"]
