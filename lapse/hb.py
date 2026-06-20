from __future__ import annotations

from .model import Event, Trace


def intervals_overlap_or_unknown(a: Event, b: Event) -> bool:
    """True if a and b could overlap in real time.

    Degenerate/unset intervals (t_end <= t_start, e.g. all-zero synthetic or
    provoke traces) mean timing is UNKNOWN -> return True so timing never
    suppresses concurrency we cannot rule out. Only genuine, disjoint
    intervals return False.
    """
    if a.t_end <= a.t_start or b.t_end <= b.t_start:
        return True
    return a.t_start < b.t_end and b.t_start < a.t_end


class HappensBefore:
    """Happens-before partial order over a trace, derived from the spawn tree.

    A happens-before B iff A is a causal ancestor of B (reachable by following
    B's parent_id chain). Two distinct events are concurrent iff neither is an
    ancestor of the other. (Concurrency is PURE happens-before; execution-time
    interval overlap is used by detect() only to set OBSERVED vs POTENTIAL
    confidence, never to suppress a race.)
    """

    def __init__(self, trace: Trace) -> None:
        self._by_id: dict[str, Event] = trace.by_id()
        self._ancestors: dict[str, set[str]] = {
            e.id: self._compute_ancestors(e) for e in trace.events
        }

    def _compute_ancestors(self, event: Event) -> set[str]:
        acc: set[str] = set()
        pid = event.parent_id
        while pid is not None and pid in self._by_id and pid not in acc:
            acc.add(pid)
            pid = self._by_id[pid].parent_id
        return acc

    def happens_before(self, a_id: str, b_id: str) -> bool:
        return a_id in self._ancestors.get(b_id, set())

    def concurrent(self, a_id: str, b_id: str) -> bool:
        if a_id == b_id:
            return False
        if self.happens_before(a_id, b_id) or self.happens_before(b_id, a_id):
            return False
        a, b = self._by_id.get(a_id), self._by_id.get(b_id)
        if a is not None and b is not None:
            # Turn-ordering applies only WITHIN a branch: a later turn is causally
            # after an earlier turn only if both events are in the same branch.
            # Different branches (e.g. Send fan-out / parallel workers) are concurrent.
            same_branch = a.branch == b.branch
            if same_branch and a.turn is not None and b.turn is not None and a.turn != b.turn:
                return False
        return True
