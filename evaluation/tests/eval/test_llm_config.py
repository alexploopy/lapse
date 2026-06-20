from __future__ import annotations

import pytest

from evaluation.llm import (
    DEFAULT_CEREBRAS_MODEL,
    DEFAULT_JUDGE_VOTES,
    ENV_CEREBRAS_API_KEY,
    ENV_CEREBRAS_MODEL,
    LLM_TEMPERATURE,
    cerebras_api_key,
    cerebras_model,
    make_cerebras_llm,
)


def test_constants_unchanged():
    assert DEFAULT_CEREBRAS_MODEL == "zai-glm-4.7"
    assert ENV_CEREBRAS_MODEL == "CEREBRAS_MODEL"
    assert ENV_CEREBRAS_API_KEY == "CEREBRAS_API_KEY"
    assert LLM_TEMPERATURE == 0
    assert DEFAULT_JUDGE_VOTES == 3


def test_cerebras_model_prefers_arg_then_env_then_default(monkeypatch):
    monkeypatch.delenv(ENV_CEREBRAS_MODEL, raising=False)
    assert cerebras_model() == DEFAULT_CEREBRAS_MODEL
    monkeypatch.setenv(ENV_CEREBRAS_MODEL, "other-model")
    assert cerebras_model() == "other-model"
    assert cerebras_model("explicit") == "explicit"


def test_make_cerebras_llm_raises_without_key(monkeypatch):
    monkeypatch.delenv(ENV_CEREBRAS_API_KEY, raising=False)
    with pytest.raises(RuntimeError, match=ENV_CEREBRAS_API_KEY):
        make_cerebras_llm()


def test_judge_uses_shared_defaults(monkeypatch):
    monkeypatch.delenv(ENV_CEREBRAS_MODEL, raising=False)
    from evaluation.judge import CerebrasJudge

    j = CerebrasJudge()
    assert j.model == DEFAULT_CEREBRAS_MODEL
    assert j.k == DEFAULT_JUDGE_VOTES
