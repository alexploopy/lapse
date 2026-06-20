from __future__ import annotations

import pytest

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")


def _scripted_graph(bank):
    """A no-LLM LangGraph agent that issues two parallel deposits in one batch."""
    from langchain_core.messages import AIMessage, HumanMessage
    from langchain_core.tools import tool
    from langgraph.graph import END, START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode

    @tool
    def deposit(account: int, amount: int) -> str:
        """Deposit into an account."""
        bank[account] = bank.get(account, 0) + amount
        return f"balance[{account}]={bank[account]}"

    def model(state):
        if any(getattr(m, "tool_calls", None) for m in state["messages"]):
            return {"messages": [AIMessage(content="done")]}
        return {"messages": [AIMessage(content="", tool_calls=[
            {"name": "deposit", "args": {"account": 1, "amount": 10}, "id": "d1"},
            {"name": "deposit", "args": {"account": 1, "amount": 20}, "id": "d2"},
        ])]}

    def route(state):
        return "tools" if getattr(state["messages"][-1], "tool_calls", None) else END

    g = StateGraph(MessagesState)
    g.add_node("model", model)
    g.add_node("tools", ToolNode([deposit]))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, {"tools": "tools", END: END})
    g.add_edge("tools", "model")
    return g.compile(), HumanMessage("deposit 10 and 20 to account 1")


def test_install_captures_without_explicit_callbacks():
    from lapse.capture import install

    handler = install()
    app, msg = _scripted_graph({1: 100})
    app.invoke({"messages": [msg]})            # NOTE: no config={"callbacks": ...}
    trace = handler.build_trace()
    names = [e.tool_name for e in trace.events]
    assert names.count("deposit") == 2, names    # both tool calls captured zero-config
    assert len({e.turn for e in trace.events}) == 1   # same batch -> same turn


def test_capture_context_manager_scopes_a_handler():
    from lapse.capture import capture

    app, msg = _scripted_graph({1: 100})
    with capture() as handler:
        app.invoke({"messages": [msg]})
    assert sum(e.tool_name == "deposit" for e in handler.build_trace().events) == 2
