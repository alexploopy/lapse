from __future__ import annotations

import sqlite3


class Bank:
    """A tiny real sqlite bank. One connection (cooperative scheduler is single-threaded)."""

    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER)")
        self.conn.execute(
            "CREATE TABLE ledger (txn_id TEXT PRIMARY KEY, account INTEGER, delta INTEGER)"
        )
        self.conn.commit()

    def create_account(self, acct: int, balance: int) -> None:
        self.conn.execute("INSERT INTO accounts VALUES (?, ?)", (acct, balance))
        self.conn.commit()

    def read_balance(self, acct: int) -> int:
        return self.conn.execute(
            "SELECT balance FROM accounts WHERE id = ?", (acct,)
        ).fetchone()[0]

    def write_balance(self, acct: int, value: int) -> None:
        self.conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (value, acct))
        self.conn.commit()

    def atomic_add(self, acct: int, delta: int) -> None:
        self.conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (delta, acct))
        self.conn.commit()

    def ledger_insert_if_absent(self, txn_id: str, acct: int, delta: int) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO ledger VALUES (?, ?, ?)", (txn_id, acct, delta)
        )
        self.conn.commit()
        return cur.rowcount == 1

    def balances(self) -> dict[int, int]:
        return {r[0]: r[1] for r in self.conn.execute("SELECT id, balance FROM accounts")}

    def total(self) -> int:
        return self.conn.execute("SELECT COALESCE(SUM(balance), 0) FROM accounts").fetchone()[0]
