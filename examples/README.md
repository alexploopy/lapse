# Lapse examples

Runnable demos of Lapse catching real concurrency bugs.

- **`sqlite_lost_update.py`** — a real SQLite lost-update forced out by the scheduler (stdlib only).
  `python examples/sqlite_lost_update.py`
- **`http_lost_update.py`** — a real lost-update over real HTTP (stdlib only).
  `python examples/http_lost_update.py`
- **`cerebras_agent.py`** — a **real Cerebras LLM** drives a LangGraph ReAct agent; the model
  decides the tool calls (not hardcoded), Lapse captures them live and flags the race.
  Requires the examples extra and a key:
  `pip install -e ".[examples]" && pip install "langchain-core>=1.4.7"` then
  `CEREBRAS_API_KEY=... python examples/cerebras_agent.py 3`
  (the key is read from `.env`; install-order note: `langchain-cerebras` downgrades
  `langchain-core`, so reinstall `langchain-core>=1.4.7` after.)

These scenarios run as integration tests under `tests/integration/` (`pytest -m integration`);
the Cerebras test skips automatically when `CEREBRAS_API_KEY` is unset.
