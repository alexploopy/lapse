from __future__ import annotations

import tomllib
from pathlib import Path


def test_eval_extra_declares_expected_deps():
    data = tomllib.loads(Path("pyproject.toml").read_text())
    eval_deps = data["project"]["optional-dependencies"]["eval"]
    joined = " ".join(eval_deps)
    assert "scikit-learn" in joined
    assert "hypothesis" in joined
    assert "langchain-cerebras" in joined


def test_langchain_core_floor_preserved():
    # the eval extra must not relax the langchain-core>=1.4.7 floor used elsewhere
    data = tomllib.loads(Path("pyproject.toml").read_text())
    examples = " ".join(data["project"]["optional-dependencies"]["examples"])
    assert "langchain-core>=1.4.7" in examples


def test_base_import_has_no_eval_deps():
    # importing lapse core must not require scikit-learn/hypothesis
    import importlib

    for mod in ("lapse", "lapse.detect", "lapse.report", "lapse.hb"):
        importlib.import_module(mod)
