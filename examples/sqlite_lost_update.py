"""Live demo: a real sqlite3 lost-update forced out by the Lapse scheduler.

Run: python examples/sqlite_lost_update.py
"""
from __future__ import annotations

import asyncio
import sqlite3

from lapse.provoke.scheduler import Controller


def _fresh_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE acct (id INTEGER PRIMARY KEY, balance INTEGER)")
    conn.execute("INSERT INTO acct VALUES (1, 100)")
    conn.commit()
    return conn


def _branch(conn, controller, amount):
    async def branch():
        await controller.yield_point()
        bal = conn.execute("SELECT balance FROM acct WHERE id=1").fetchone()[0]
        await controller.yield_point()
        conn.execute("UPDATE acct SET balance=? WHERE id=1", (bal + amount,))
        conn.commit()
    return branch


async def _run(schedule):
    conn = _fresh_db()
    c = Controller(seed=0, n_branches=2, schedule=schedule)
    await c.run([_branch(conn, c, 10), _branch(conn, c, 10)])
    return conn.execute("SELECT balance FROM acct WHERE id=1").fetchone()[0]


def main() -> None:
    interleaved = asyncio.run(_run([0, 1, 0, 1]))
    serial = asyncio.run(_run([0, 0, 1, 1]))
    print(f"interleaved [0,1,0,1] -> balance {interleaved} (LOST UPDATE)" if interleaved == 110
          else f"interleaved -> {interleaved}")
    print(f"serial      [0,0,1,1] -> balance {serial} (correct)")


if __name__ == "__main__":
    main()
