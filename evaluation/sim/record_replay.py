from __future__ import annotations

import json
from pathlib import Path

from lapse.capture.langgraph import LapseCallbackHandler
from evaluation.sim.apps.bank_agent import (
    RunRecord,
    _make_bank_thread_safe,
    agent_run_config,
    make_tools,
)
from evaluation.sim.bank import Bank
from lapse.model import Trace

CASSETTE_DIR = Path(__file__).resolve().parent / "cassettes"


def record_to_json(record: RunRecord) -> str:
    return json.dumps({"prompt": record.prompt, "decisions": record.decisions}, indent=2)


def record_from_json(s: str) -> RunRecord:
    d = json.loads(s)
    return RunRecord(prompt=d["prompt"], decisions=d["decisions"])


def load_cassette(name: str) -> RunRecord:
    return record_from_json((CASSETTE_DIR / f"{name}.json").read_text(encoding="utf-8"))


class _ScriptedModel:
    """Emits recorded tool-call batches in order; no LLM. AIMessage per step, then stop."""

    def __init__(self, decisions: list):
        self._decisions = decisions
        self._i = 0

    def __call__(self, state):
        from langchain_core.messages import AIMessage

        if self._i >= len(self._decisions):
            return {"messages": [AIMessage(content="done")]}
        batch = self._decisions[self._i]
        self._i += 1
        return {"messages": [AIMessage(content="", tool_calls=[
            {"name": tc["name"], "args": tc["args"], "id": tc["id"]} for tc in batch])]}


def replay(record: RunRecord, bank: Bank) -> Trace:
    from langgraph.graph import END, START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode

    _make_bank_thread_safe(bank)  # FIRST — before make_tools/ToolNode
    tools = make_tools(bank)
    model = _ScriptedModel(record.decisions)

    def route(state):
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else END

    g = StateGraph(MessagesState)
    g.add_node("model", model)
    g.add_node("tools", ToolNode(tools))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, {"tools": "tools", END: END})
    g.add_edge("tools", "model")
    app = g.compile()

    from langchain_core.messages import HumanMessage
    handler = LapseCallbackHandler()
    app.invoke({"messages": [HumanMessage(record.prompt)]},
               config=agent_run_config(handler))
    return handler.build_trace()
