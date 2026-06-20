from __future__ import annotations

import pytest

pytest.importorskip("langgraph")


def _scripted_graph(deposits):
    """A no-LLM LangGraph agent issuing the given (account, amount) deposits in one batch."""
    from langchain_core.messages import AIMessage, HumanMessage
    from langchain_core.tools import tool
    from langgraph.graph import END, START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode

    bank = {}

    @tool
    def deposit(account: int, amount: int) -> str:
        """Deposit into an account."""
        bank[account] = bank.get(account, 0) + amount
        return f"balance[{account}]={bank[account]}"

    def model(state):
        if any(getattr(m, "tool_calls", None) for m in state["messages"]):
            return {"messages": [AIMessage(content="done")]}
        return {"messages": [AIMessage(content="", tool_calls=[
            {"name": "deposit", "args": {"account": a, "amount": m}, "id": f"d{i}"}
            for i, (a, m) in enumerate(deposits)])]}

    def route(state):
        return "tools" if getattr(state["messages"][-1], "tool_calls", None) else END

    g = StateGraph(MessagesState)
    g.add_node("model", model)
    g.add_node("tools", ToolNode([deposit]))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, {"tools": "tools", END: END})
    g.add_edge("tools", "model")
    return g.compile(), HumanMessage("go")


def test_lapse_capture_fixture_flags_a_racy_run(lapse_capture):
    from lapse.pytest_plugin import assert_no_races

    app, msg = _scripted_graph([(1, 10), (1, 20)])   # two deposits, SAME account -> race
    app.invoke({"messages": [msg]})                  # zero-config: fixture captures it
    with pytest.raises(AssertionError):
        assert_no_races(lapse_capture.build_trace())


def test_lapse_capture_fixture_passes_clean_run(lapse_capture):
    from lapse.pytest_plugin import assert_no_races

    app, msg = _scripted_graph([(1, 10), (2, 20)])   # distinct accounts -> no race
    app.invoke({"messages": [msg]})
    assert_no_races(lapse_capture.build_trace())      # does not raise
