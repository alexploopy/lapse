from __future__ import annotations

import contextlib
import sqlite3
import threading
from dataclasses import dataclass, field

from lapse.capture.langgraph import LapseCallbackHandler
from evaluation.sim.bank import Bank
from lapse.model import Trace

AGENT_RECURSION_LIMIT = 8   # max LangGraph model/tool steps (live AND replay must match)
MAX_CONCURRENCY = 1         # single-flight ToolNode execution (load-bearing — see _make_bank_thread_safe)


def agent_run_config(handler) -> dict:
    """Shared invoke config so the live run and the replay use identical limits."""
    return {
        "callbacks": [handler],
        "recursion_limit": AGENT_RECURSION_LIMIT,
        "max_concurrency": MAX_CONCURRENCY,
    }


def _op_lock(bank):
    lock = getattr(bank, "_op_lock", None)
    return lock if lock is not None else contextlib.nullcontext()


def _make_bank_thread_safe(bank: Bank) -> None:
    """Replace bank.conn with a cross-thread-safe connection (check_same_thread=False).

    LangGraph's ToolNode runs tools in a thread pool even with max_concurrency=1,
    so the SQLite connection must allow cross-thread access. We back up the
    in-memory DB into a new connection that has check_same_thread=False.

    Also attaches a per-bank lock so concurrent tool calls serialize their RMW
    operations, preventing non-deterministic balances and sqlite3.InterfaceError.
    """
    new_conn = sqlite3.connect(":memory:", check_same_thread=False)
    bank.conn.backup(new_conn)
    bank.conn.close()
    bank.conn = new_conn
    bank._op_lock = threading.Lock()


@dataclass
class RunRecord:
    prompt: str
    decisions: list = field(default_factory=list)  # [[{"name","args","id"}, ...], ...]


def make_tools(bank: Bank) -> list:
    from langchain_core.tools import tool

    @tool
    def deposit(account: int, amount: float) -> str:
        """Deposit a dollar amount into a bank account."""
        with _op_lock(bank):
            bal = bank.read_balance(account)
            bank.write_balance(account, int(bal + amount))
            return f"balance[{account}]={bank.read_balance(account)}"

    @tool
    def withdraw(account: int, amount: float) -> str:
        """Withdraw a dollar amount from a bank account."""
        with _op_lock(bank):
            bal = bank.read_balance(account)
            bank.write_balance(account, int(bal - amount))
            return f"balance[{account}]={bank.read_balance(account)}"

    @tool
    def transfer(src: int, dst: int, amount: float) -> str:
        """Transfer a dollar amount from one account to another."""
        with _op_lock(bank):
            sbal = bank.read_balance(src)
            bank.write_balance(src, int(sbal - amount))
            bank.atomic_add(dst, int(amount))
            return f"balance[{src}]={bank.read_balance(src)}"

    return [deposit, withdraw, transfer]


def build_bank_agent(bank: Bank, llm=None):
    from langgraph.graph import END, START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode

    _make_bank_thread_safe(bank)
    tools = make_tools(bank)
    if llm is None:
        from evaluation.llm import make_cerebras_llm
        llm = make_cerebras_llm()
    bound = llm.bind_tools(tools)

    def call_model(state):
        return {"messages": [bound.invoke(state["messages"])]}

    def route(state):
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else END

    g = StateGraph(MessagesState)
    g.add_node("model", call_model)
    g.add_node("tools", ToolNode(tools))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, {"tools": "tools", END: END})
    g.add_edge("tools", "model")
    return g.compile()


def run_live(prompt: str, bank: Bank, llm=None) -> tuple:
    from langchain_core.messages import AIMessage, HumanMessage

    agent = build_bank_agent(bank, llm=llm)
    handler = LapseCallbackHandler()
    result = agent.invoke(
        {"messages": [HumanMessage(prompt)]},
        config=agent_run_config(handler),
    )
    decisions: list = []
    for m in result["messages"]:
        if isinstance(m, AIMessage) and getattr(m, "tool_calls", None):
            decisions.append([{"name": tc["name"], "args": tc["args"], "id": tc["id"]}
                              for tc in m.tool_calls])
    return handler.build_trace(), RunRecord(prompt=prompt, decisions=decisions)
