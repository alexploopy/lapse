from __future__ import annotations

import json
from typing import Any

from lapse.capture.recorder import Recorder

try:  # openai-agents is an optional extra; usable without it in tests via duck typing.
    from agents.tracing import TracingProcessor as _Base
except Exception:  # pragma: no cover - exercised only when openai-agents is absent
    _Base = object


def _is_function_span(span: Any) -> bool:
    data = getattr(span, "span_data", None)
    return data is not None and getattr(data, "type", None) == "function"


def _parse_args(raw: Any) -> dict:
    """Parse a function span's `input` (a JSON string of tool-call args) into a dict.
    Defensive: anything that isn't a JSON object becomes {}."""
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return {}
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


class LapseTracingProcessor(_Base):  # type: ignore[misc, valid-type]
    """OpenAI Agents SDK tracing processor that records function-span tool calls
    into a shared Lapse Recorder. Non-function spans are ignored."""

    def __init__(self, recorder: Recorder) -> None:
        self._recorder = recorder

    def on_span_start(self, span: Any) -> None:
        if not _is_function_span(span):
            return
        data = span.span_data
        self._recorder.start(
            getattr(span, "span_id", None) or "",
            getattr(data, "name", None) or "tool",
            _parse_args(getattr(data, "input", None)),
            parent_id=getattr(span, "parent_id", None),
        )

    def on_span_end(self, span: Any) -> None:
        if not _is_function_span(span):
            return
        call_id = getattr(span, "span_id", None) or ""
        err = getattr(span, "error", None)
        if err is not None:
            self._recorder.error(call_id, err if isinstance(err, BaseException) else RuntimeError(str(err)))
        else:
            self._recorder.end(call_id, getattr(span.span_data, "output", None))

    # TracingProcessor interface — Lapse only cares about spans.
    def on_trace_start(self, trace: Any) -> None: ...
    def on_trace_end(self, trace: Any) -> None: ...
    def shutdown(self) -> None: ...
    def force_flush(self) -> None: ...
