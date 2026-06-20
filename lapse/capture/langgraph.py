from __future__ import annotations

from typing import Any, Optional

from lapse.capture.recorder import Recorder
from lapse.model import Trace
from lapse.serde import DEFAULT_TOOL_NAME, call_key as _call_key, jsonable as _to_jsonable  # noqa: F401 (_call_key re-exported for back-compat)

try:  # langchain-core is an optional extra; the handler is usable without it in tests.
    from langchain_core.callbacks import BaseCallbackHandler as _Base
except Exception:  # pragma: no cover - exercised only when langchain-core is absent
    _Base = object


def _looks_like_retry(tags: Any, meta: Any) -> bool:
    """True when the framework signals this call is a retry attempt.

    LangChain surfaces retries inconsistently; accept a 'retry' tag or a metadata
    attempt-count > 1 when present. Precision-first: absent an explicit signal we
    do NOT infer a retry from identical args alone (a concurrent same-batch pair
    with identical args is a genuine race, not a retry)."""
    for t in (tags or []):
        if "retry" in str(t).lower():
            return True
    if isinstance(meta, dict):
        if meta.get("retry") or meta.get("is_retry"):
            return True
        attempt = meta.get("retry_attempt", meta.get("attempt"))
        if attempt is not None:
            try:
                return int(attempt) > 1
            except (TypeError, ValueError):
                return False
    return False


class LapseCallbackHandler(_Base):  # type: ignore[misc, valid-type]
    """LangChain callback handler that records tool calls into a Lapse Trace."""

    def __init__(self) -> None:
        super().__init__()
        self._recorder = Recorder()

    def on_tool_start(
        self,
        serialized: Optional[dict],
        input_str: str,
        *,
        run_id: Any,
        parent_run_id: Any = None,
        inputs: Optional[dict] = None,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id)
        prid = str(parent_run_id) if parent_run_id is not None else None
        name = (serialized or {}).get("name", DEFAULT_TOOL_NAME)
        args = inputs if inputs is not None else {"input": input_str}
        meta = kwargs.get("metadata") or {}
        branch = meta.get("checkpoint_ns") or meta.get("langgraph_node") or None
        retry_signal = _looks_like_retry(kwargs.get("tags"), meta)
        self._recorder.start(rid, name, dict(args), parent_id=prid,
                             branch=branch, retry_signal=retry_signal)

    def on_tool_end(self, output: Any, *, run_id: Any, **kwargs: Any) -> None:
        self._recorder.end(str(run_id), _to_jsonable(output))

    def on_tool_error(self, error: BaseException, *, run_id: Any, **kwargs: Any) -> None:
        self._recorder.error(str(run_id), error)

    def build_trace(self) -> Trace:
        return self._recorder.build_trace()
