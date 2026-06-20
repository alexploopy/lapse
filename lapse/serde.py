from __future__ import annotations

import json
from typing import Any

# Placeholder tool name when a capture adapter cannot recover the real name.
DEFAULT_TOOL_NAME = "tool"

# Types that survive a JSON round-trip unchanged; everything else is stringified.
_JSONABLE_TYPES = (str, int, float, bool, type(None), list, dict)


def call_key(tool_name: str, args: dict) -> str:
    """Canonical (tool, args) key used for retry-matching and cassette record/replay.

    MUST stay identical across capture and cassette — both call this. The
    serialized form is persisted in cassette JSON; do not change it casually.
    """
    return f"{tool_name}|{json.dumps(args, sort_keys=True, default=str)}"


def jsonable(value: Any) -> Any:
    """Coerce a tool result/arg into a JSON-serializable value (lossy for objects)."""
    if isinstance(value, _JSONABLE_TYPES):
        return value
    return str(value)
