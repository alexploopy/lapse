from __future__ import annotations

import os

# Cerebras LLM configuration shared by the judge, the user-simulator, and the
# banking agent. langchain_cerebras is imported lazily so importing this module
# never requires the optional dependency.
DEFAULT_CEREBRAS_MODEL = "zai-glm-4.7"
ENV_CEREBRAS_MODEL = "CEREBRAS_MODEL"
ENV_CEREBRAS_API_KEY = "CEREBRAS_API_KEY"
LLM_TEMPERATURE = 0          # deterministic decoding for reproducible eval
DEFAULT_JUDGE_VOTES = 3      # self-consistency votes per judge call


def cerebras_model(model: str | None = None) -> str:
    return model or os.environ.get(ENV_CEREBRAS_MODEL, DEFAULT_CEREBRAS_MODEL)


def cerebras_api_key(api_key: str | None = None) -> str | None:
    return api_key or os.environ.get(ENV_CEREBRAS_API_KEY)


def make_cerebras_llm(model: str | None = None, api_key: str | None = None):
    """Construct a ChatCerebras client. Raises RuntimeError if no API key is set."""
    key = cerebras_api_key(api_key)
    if not key:
        raise RuntimeError(f"{ENV_CEREBRAS_API_KEY} not set")
    from langchain_cerebras import ChatCerebras

    return ChatCerebras(model=cerebras_model(model), api_key=key, temperature=LLM_TEMPERATURE)
