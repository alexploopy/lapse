# evaluation/sim/user_sim.py
from __future__ import annotations

PERSONAS: list = [
    {"id": "double_deposit",
     "goal": "You are a bank customer. You want to deposit your $10 and $20 paychecks "
             "into account 1 right now, both at once."},
    {"id": "rapid_transfers",
     "goal": "You are a bank customer. You want to move $10 from account 1 to account 2 "
             "twice in immediate succession."},
]

_SYS = ("You convert a bank customer's goal into ONE concise instruction for a banking "
        "agent that has deposit/withdraw/transfer tools. The instruction must tell the "
        "agent to issue the relevant tool calls together in a single step. Output only "
        "the instruction, no preamble.")


def _llm(llm=None):
    if llm is not None:
        return llm
    from evaluation.llm import make_cerebras_llm
    return make_cerebras_llm()


def simulate_user_turn(goal: str, history: list, llm=None) -> str:
    from langchain_core.messages import HumanMessage, SystemMessage
    msgs = [SystemMessage(_SYS), HumanMessage(goal)]
    for h in history:
        msgs.append(HumanMessage(h))
    return _llm(llm).invoke(msgs).content


def workload_prompt(persona: dict, llm=None) -> str:
    return simulate_user_turn(persona["goal"], [], llm=llm)
