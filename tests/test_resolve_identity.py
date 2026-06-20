from __future__ import annotations

from lapse.model import Event, Op
from lapse.resolve import _heuristic_resource_id, _heuristic_accesses


def _ev(tool, **args):
    return Event(id="e", tool_name=tool, args=args)


def test_same_entity_extra_differing_args_collide():
    # the differing amount must NOT change resource identity
    a = _heuristic_resource_id(_ev("deposit", account=1, amount=10))
    b = _heuristic_resource_id(_ev("deposit", account=1, amount=20))
    assert a == b == "tool://deposit/1"


def test_distinct_entities_do_not_collide():
    a = _heuristic_resource_id(_ev("transfer", from_account=1, to_account=9))
    b = _heuristic_resource_id(_ev("transfer", from_account=2, to_account=9))
    assert a != b


def test_nonstandard_identifier_keys_are_recognized():
    assert _heuristic_resource_id(_ev("notify", recipient="u1")) == "tool://notify/u1"
    assert _heuristic_resource_id(_ev("update", entity_id="x42")) == "tool://update/x42"


def test_domain_key_outranks_generic_id():
    # a domain identifier (account) is more specific than a generic id
    assert _heuristic_resource_id(_ev("op", id=999, account=1)) == "tool://op/1"


def test_no_identifier_falls_back_to_bare_tool_not_argblob():
    rid = _heuristic_resource_id(_ev("ping", verbose=True, mode="x"))
    assert rid == "tool://ping"   # coarse over-collapse, never an arg-blob


def test_transfer_emits_an_access_for_each_account():
    accs = _heuristic_accesses(_ev("transfer", from_account=1, to_account=9), Op.WRITE, "default")
    assert {a.resource_id for a in accs} == {"tool://transfer/1", "tool://transfer/9"}
    assert all(a.op is Op.WRITE and a.provenance == "default" for a in accs)


def test_single_entity_tool_emits_one_access():
    accs = _heuristic_accesses(_ev("deposit", account=1, amount=10), Op.WRITE, "default")
    assert [a.resource_id for a in accs] == ["tool://deposit/1"]


def test_generic_id_dropped_when_domain_id_present():
    accs = _heuristic_accesses(_ev("op", id=999, account=1), Op.WRITE, "default")
    assert [a.resource_id for a in accs] == ["tool://op/1"]


def test_no_identifier_falls_back_to_bare_tool():
    accs = _heuristic_accesses(_ev("ping", verbose=True), Op.WRITE, "default")
    assert [a.resource_id for a in accs] == ["tool://ping"]
