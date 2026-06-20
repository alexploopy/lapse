# lapse/capture/__init__.py
"""Capture adapters: turn agent runs into a normalized Lapse Trace."""
from __future__ import annotations

import contextlib
import threading
from contextvars import ContextVar
from typing import Optional

from lapse.capture.langgraph import LapseCallbackHandler
from lapse.capture.openai_agents import LapseTracingProcessor
from lapse.capture.recorder import Recorder

__all__ = ["LapseCallbackHandler", "LapseTracingProcessor", "Recorder", "install", "capture"]

_HANDLER_VAR: ContextVar = ContextVar("lapse_capture_handler", default=None)
_RECORDER_VAR: ContextVar = ContextVar("lapse_capture_recorder", default=None)
_LC_REGISTERED = False
_OAI_REGISTERED = False
_REG_LOCK = threading.Lock()


def _ensure_langchain_registered() -> None:
    """Register the context var as an inheritable callback hook exactly once."""
    global _LC_REGISTERED
    if _LC_REGISTERED:
        return
    with _REG_LOCK:
        if _LC_REGISTERED:
            return
        try:
            from langchain_core.tracers.context import register_configure_hook
        except Exception:
            return
        register_configure_hook(_HANDLER_VAR, True)
        _LC_REGISTERED = True


class _ActiveRecorderProcessor(LapseTracingProcessor):
    """A single globally-registered OpenAI processor that forwards to whatever
    Recorder is active in this context (no-op when none)."""

    def __init__(self) -> None:
        super().__init__(recorder=None)  # type: ignore[arg-type]

    def on_span_start(self, span) -> None:
        rec = _RECORDER_VAR.get()
        if rec is not None:
            LapseTracingProcessor(rec).on_span_start(span)

    def on_span_end(self, span) -> None:
        rec = _RECORDER_VAR.get()
        if rec is not None:
            LapseTracingProcessor(rec).on_span_end(span)


def _ensure_openai_registered() -> None:
    """Register the once-per-process OpenAI Agents SDK tracing processor."""
    global _OAI_REGISTERED
    if _OAI_REGISTERED:
        return
    with _REG_LOCK:
        if _OAI_REGISTERED:
            return
        try:
            import agents
        except Exception:
            return
        agents.add_trace_processor(_ActiveRecorderProcessor())
        _OAI_REGISTERED = True


def _active_openai_processor() -> Optional[LapseTracingProcessor]:
    """Return a NEW LapseTracingProcessor writing to the currently-active recorder,
    or None when no recorder is active in this context.

    NOTE: this is NOT the SDK-registered _ActiveRecorderProcessor singleton; it
    creates a fresh processor each call. Intended for direct use in tests that need
    to exercise the OpenAI span wiring without going through the SDK's global
    trace-processor list."""
    if _RECORDER_VAR.get() is None:
        return None
    return LapseTracingProcessor(_RECORDER_VAR.get())


def install() -> LapseCallbackHandler:
    """Attach a Lapse capture handler to ALL LangChain/LangGraph runs in this
    process (zero-config — no per-graph edits). Also registers the OpenAI
    Agents SDK processor if the SDK is installed. Returns the handler; call
    ``handler.build_trace()`` after the agent has run."""
    _ensure_langchain_registered()
    _ensure_openai_registered()
    recorder = Recorder()
    handler = LapseCallbackHandler()
    handler._recorder = recorder
    _RECORDER_VAR.set(recorder)
    _HANDLER_VAR.set(handler)
    return handler


@contextlib.contextmanager
def capture():
    """Capture tool calls for any LangChain/LangGraph or OpenAI-Agents run
    inside the block. Both adapters share a single Recorder."""
    _ensure_langchain_registered()
    _ensure_openai_registered()
    recorder = Recorder()
    handler = LapseCallbackHandler()
    handler._recorder = recorder
    rtok = _RECORDER_VAR.set(recorder)
    htok = _HANDLER_VAR.set(handler)
    try:
        yield handler
    finally:
        _HANDLER_VAR.reset(htok)
        _RECORDER_VAR.reset(rtok)
