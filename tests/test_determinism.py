from __future__ import annotations

import random
import uuid

from lapse.determinism import deterministic


def _draw():
    return [random.random(), str(uuid.uuid4()), random.randint(0, 1_000_000)]


def test_same_seed_reproduces_random_and_uuid():
    with deterministic(42):
        a = _draw()
    with deterministic(42):
        b = _draw()
    assert a == b


def test_different_seed_differs():
    with deterministic(1):
        a = _draw()
    with deterministic(2):
        b = _draw()
    assert a != b


def test_uuid4_restored_after_context():
    original = uuid.uuid4
    with deterministic(7):
        assert uuid.uuid4 is not original  # patched inside
    assert uuid.uuid4 is original  # restored on exit


def test_uuid4_returns_real_uuid_objects():
    with deterministic(3):
        u = uuid.uuid4()
    assert isinstance(u, uuid.UUID)
    assert u.version == 4
