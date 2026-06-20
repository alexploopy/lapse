from __future__ import annotations

import contextlib
from typing import Callable, TypeVar

F = TypeVar("F", bound=Callable)

# tool_name -> list of (op, template); op is "read" or "write"
_FOOTPRINTS: dict[str, list[tuple[str, str]]] = {}

# tool_name -> list of commutative templates
_COMMUTATIVE: dict[str, list[str]] = {}


def _register(op: str, template: str) -> Callable[[F], F]:
    def deco(fn: F) -> F:
        _FOOTPRINTS.setdefault(fn.__name__, []).append((op, template))
        return fn

    return deco


def reads(template: str) -> Callable[[F], F]:
    """Declare that the decorated tool READS the given resource template."""
    return _register("read", template)


def writes(template: str) -> Callable[[F], F]:
    """Declare that the decorated tool WRITES the given resource template."""
    return _register("write", template)


def commutative(template: str) -> Callable[[F], F]:
    """Declare that the decorated tool's effect on the given resource COMMUTES
    (order-independent — counters, append-only logs, set inserts)."""
    def deco(fn: F) -> F:
        _COMMUTATIVE.setdefault(fn.__name__, []).append(template)
        return fn
    return deco


def footprints_for(tool_name: str) -> list[tuple[str, str]]:
    return list(_FOOTPRINTS.get(tool_name, []))


def commutative_for(tool_name: str) -> list[str]:
    return list(_COMMUTATIVE.get(tool_name, []))


def clear_footprints() -> None:
    _FOOTPRINTS.clear()
    _COMMUTATIVE.clear()


@contextlib.contextmanager
def footprints_snapshot():
    """Restore the global footprint registry to its prior state on exit.

    Used by `lapse run` so executing a user's agent script (which may declare
    @reads/@writes) does not permanently mutate process-global state.
    """
    saved = {k: list(v) for k, v in _FOOTPRINTS.items()}
    saved_commutative = {k: list(v) for k, v in _COMMUTATIVE.items()}
    try:
        yield
    finally:
        _FOOTPRINTS.clear()
        _FOOTPRINTS.update({k: list(v) for k, v in saved.items()})
        _COMMUTATIVE.clear()
        _COMMUTATIVE.update({k: list(v) for k, v in saved_commutative.items()})
