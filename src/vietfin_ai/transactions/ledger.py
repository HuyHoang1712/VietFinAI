"""Synthetic demo ledger. Negative amounts represent expenses in whole VND."""

import sqlite3
from contextlib import closing
from pathlib import Path

SYNTHETIC_ROWS = [
    (1, "2026-04-30", "Ăn uống", -45_000),
    (2, "2026-05-01", "Lương", 12_000_000),
    (3, "2026-05-01", "Ăn uống", -50_000),
    (4, "2026-05-10", "Đi lại", -120_000),
    (5, "2026-05-31", "Ăn uống", -85_000),
    (6, "2026-06-01", "Đi lại", -30_000),
]


def initialize(path: Path) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS demo_transactions (
                id INTEGER PRIMARY KEY,
                day TEXT NOT NULL,
                category TEXT NOT NULL,
                amount INTEGER NOT NULL
            )
        """)
        db.executemany(
            "INSERT INTO demo_transactions VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
            SYNTHETIC_ROWS,
        )


def spending(path: Path, month: str) -> dict[str, int]:
    with closing(sqlite3.connect(path)) as db:
        return dict(
            db.execute(
                """
            SELECT category, SUM(-amount) AS spent
            FROM demo_transactions
            WHERE substr(day, 1, 7) = ? AND amount < 0
            GROUP BY category ORDER BY spent DESC, category
        """,
                (month,),
            )
        )
