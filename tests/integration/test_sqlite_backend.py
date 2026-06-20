from __future__ import annotations

import asyncio
import sqlite3

import pytest

from lapse.provoke.scheduler import Controller
from lapse.provoke.serializability import Transaction, check_serializable

pytestmark = pytest.mark.integration


def _fresh_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")  # one shared connection (cooperative scheduler => single-threaded)
    conn.execute("CREATE TABLE acct (id INTEGER PRIMARY KEY, balance INTEGER)")
    conn.execute("INSERT INTO acct VALUES (1, 100)")
    conn.commit()
    return conn


def _sqlite_branch(conn, controller, amount):
    async def branch():
        await controller.yield_point()                      # schedulable point before the read
        bal = conn.execute("SELECT balance FROM acct WHERE id=1").fetchone()[0]
        await controller.yield_point()                      # interleave window between read and write
        conn.execute("UPDATE acct SET balance=? WHERE id=1", (bal + amount,))
        conn.commit()
    return branch


async def _run(schedule=None, seed=0):
    conn = _fresh_db()
    c = Controller(seed=seed, n_branches=2, schedule=schedule)
    await c.run([_sqlite_branch(conn, c, 10), _sqlite_branch(conn, c, 10)])
    return conn.execute("SELECT balance FROM acct WHERE id=1").fetchone()[0]


def test_sqlite_interleaving_causes_real_lost_update():
    # forced interleave: both read 100 before either writes => real DB ends at 110
    assert asyncio.run(_run(schedule=[0, 1, 0, 1])) == 110


def test_sqlite_serial_schedule_is_correct():
    # serial: b0 read+write, then b1 read+write => 120
    assert asyncio.run(_run(schedule=[0, 0, 1, 1])) == 120


def test_sqlite_seed_sweep_finds_lost_update():
    seeds = [s for s in range(200) if asyncio.run(_run(seed=s)) == 110]
    assert seeds, "no seed provoked the lost update"


def test_sqlite_lost_update_is_non_serializable():
    def apply(store):
        store["balance"] += 10
    txns = [Transaction(0, apply), Transaction(1, apply)]
    assert check_serializable(txns, {"balance": 100}, {"balance": 110}).serializable is False
    assert check_serializable(txns, {"balance": 100}, {"balance": 120}).serializable is True
