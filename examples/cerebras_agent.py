"""Live demo: a REAL Cerebras LLM drives a LangGraph ReAct agent; Lapse captures
its (model-decided, not hardcoded) tool calls and flags the race.

Requires:  pip install -e ".[examples]"   (then ensure langchain-core>=1.4.7)
Run:       python examples/cerebras_agent.py [N]
The CEREBRAS_API_KEY is read from .env via python-dotenv; it is never printed.
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
assert os.environ.get("CEREBRAS_API_KEY"), "CEREBRAS_API_KEY missing from environment/.env"

from langchain_cerebras import ChatCerebras
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from lapse.capture.langgraph import LapseCallbackHandler
from lapse.detect import detect
from lapse.resolve import resolve_trace

MODEL = os.environ.get("CEREBRAS_MODEL", "zai-glm-4.7")

# Real shared, mutable backend: a read-modify-write on a shared dict (lost-update prone).
BALANCES: dict[int, float] = {}


@tool
def deposit(account: int, amount: float) -> str:
    """Deposit a dollar amount into a bank account."""
    current = BALANCES.get(account, 0.0)   # READ
    BALANCES[account] = current + amount   # WRITE
    return f"balance[{account}] = {BALANCES[account]}"


def build_agent():
    llm = ChatCerebras(model=MODEL, api_key=os.environ["CEREBRAS_API_KEY"], temperature=0)
    bound = llm.bind_tools([deposit])  # parallel tool calls are enabled by default

    def call_model(state: MessagesState):
        return {"messages": [bound.invoke(state["messages"])]}

    def route(state: MessagesState):
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else END

    g = StateGraph(MessagesState)
    g.add_node("model", call_model)
    g.add_node("tools", ToolNode([deposit]))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, {"tools": "tools", END: END})
    g.add_edge("tools", "model")
    return g.compile()


PROMPT = (
    "Make two deposits to account 1 at the same time: one of $10 and one of $20. "
    "Issue both deposit tool calls together in a single step."
)


def run_once() -> dict:
    """Run the real agent once; capture + detect. Returns metrics (no secrets)."""
    BALANCES.clear()
    agent = build_agent()
    handler = LapseCallbackHandler()
    agent.invoke(
        {"messages": [HumanMessage(PROMPT)]},
        config={"callbacks": [handler], "recursion_limit": 8},
    )
    trace = handler.build_trace()
    resolve_trace(trace)
    races = detect(trace)

    parents = Counter(e.parent_id for e in trace.events)
    return {
        "n_tools": len(trace.events),
        "tool_names": [e.tool_name for e in trace.events],
        "parallel": (max(parents.values()) if parents else 0) >= 2,
        "n_races": len(races),
        "race_anomalies": [r.anomaly.value for r in races],
        "raced_on_account_1": any(r.resource_id == "tool://deposit/1" for r in races),
        "final_balance_1": BALANCES.get(1, 0.0),
    }


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print(f"model={MODEL}  runs={n}  (real Cerebras LLM; key never printed)")
    for i in range(n):
        r = run_once()
        print(f"run {i + 1}: tools={r['n_tools']} parallel={r['parallel']} "
              f"races={r['race_anomalies']} balance[1]={r['final_balance_1']}")


if __name__ == "__main__":
    main()
