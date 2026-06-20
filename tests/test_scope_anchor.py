from __future__ import annotations

from pathlib import Path


def test_readme_states_scope_anchor_and_gate():
    r = Path("README.md").read_text()
    assert "test time" in r.lower() or "test-time" in r.lower()
    assert "side-effect race" in r.lower()
    # the eval harness is no longer presented as a product feature
    assert "lapse eval" not in r


def test_eval_docs_live_with_the_harness():
    assert Path("evaluation/README.md").exists()
    assert not Path("docs/eval.md").exists()
