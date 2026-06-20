from __future__ import annotations

import json
from collections import defaultdict, deque
from typing import Any

from lapse.serde import call_key as _key


class CassetteMiss(KeyError):
    """No recorded result remains for the requested tool call."""


class Cassette:
    """Records tool-call results and replays them deterministically by call key."""

    def __init__(self) -> None:
        # key -> ordered list of recorded results (for to_json stability)
        self._recorded: dict[str, list[Any]] = defaultdict(list)
        # key -> queue of not-yet-replayed results
        self._pending: dict[str, deque] = defaultdict(deque)

    def record(self, tool_name: str, args: dict, result: Any) -> None:
        k = _key(tool_name, args)
        self._recorded[k].append(result)
        self._pending[k].append(result)

    def replay(self, tool_name: str, args: dict) -> Any:
        k = _key(tool_name, args)
        q = self._pending.get(k)
        if not q:
            raise CassetteMiss(f"no recorded result for {k}")
        return q.popleft()

    def to_json(self) -> str:
        return json.dumps({"entries": dict(self._recorded)}, indent=2)

    @classmethod
    def from_json(cls, s: str) -> Cassette:
        data = json.loads(s)
        c = cls()
        for k, results in data.get("entries", {}).items():
            for r in results:
                c._recorded[k].append(r)
                c._pending[k].append(r)
        return c
