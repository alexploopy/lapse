from __future__ import annotations

from lapse.provoke.demo import lost_update_demo, DEMOS, DemoSpec
from lapse.provoke import provoke


def test_demo_spec_shape():
    spec = lost_update_demo()
    assert isinstance(spec, DemoSpec)
    assert spec.n_branches == 2
    assert spec.resource_id in spec.initial_state
    assert "lost-update" in DEMOS


def test_demo_is_provokable():
    spec = lost_update_demo()
    result = provoke(
        branch_factory=spec.branch_factory,
        transactions=spec.transactions,
        initial_state=spec.initial_state,
        resource_id=spec.resource_id,
        n_branches=spec.n_branches,
        seeds=range(40),
    )
    assert result.minimal_violation is not None
