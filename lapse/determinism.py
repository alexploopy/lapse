from __future__ import annotations

import contextlib
import random
import uuid
from typing import Iterator


@contextlib.contextmanager
def deterministic(seed: int) -> Iterator[None]:
    """Pin RNG and UUID generation for the duration of the block.

    Reseeds the global `random` module and replaces `uuid.uuid4` with a
    deterministic, seeded generator. Restores both on exit. Same seed =>
    identical random.random()/uuid.uuid4() sequences.
    """
    prev_state = random.getstate()
    prev_uuid4 = uuid.uuid4
    rng = random.Random(seed)
    random.seed(seed)

    def fake_uuid4() -> uuid.UUID:
        # 122 random bits + version/variant => a valid RFC-4122 v4 UUID.
        return uuid.UUID(int=rng.getrandbits(128), version=4)

    uuid.uuid4 = fake_uuid4  # type: ignore[assignment]
    try:
        yield
    finally:
        uuid.uuid4 = prev_uuid4  # type: ignore[assignment]
        random.setstate(prev_state)
