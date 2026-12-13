import csv
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .synthetic import CATEGORIES, SEED, Transaction, generate

TOPICS = {"literacy", "terms", "processing", "refunds", "security", "safety", "faq"}


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    document_id: str
    title: str = Field(min_length=1)
    source: Literal["VietFin AI · Tài liệu minh họa hư cấu"]
    source_type: Literal["fictional_demo"]
    created_at: AwareDatetime
    content: str = Field(pattern=r"^Minh họa hư cấu, không phải chính sách chính thức\. \S")


def documents(file: Path) -> list[Document]:
    docs = [
        Document.model_validate_json(line) for line in file.read_text(encoding="utf-8").splitlines()
    ]
    if len(docs) != len(TOPICS) or {d.document_id for d in docs} != {f"demo-{t}" for t in TOPICS}:
        raise ValueError("Duplicate, missing or unexpected document ID")
    return docs


def validate(folder: Path, seed: int = SEED) -> int:
    with (folder / "transactions.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(Transaction.model_fields):
            raise ValueError("Unexpected CSV header")
        rows = [Transaction.model_validate(row) for row in reader]
    if (
        len(rows) < 2000
        or len({r.user_id for r in rows}) < 2
        or {r.category for r in rows} != CATEGORIES
        or len({r.transaction_id for r in rows}) != len(rows)
    ):
        raise ValueError("Insufficient coverage or duplicate transaction IDs")
    if rows != generate(seed):
        raise ValueError("CSV differs from seeded dataset")
    uri = (folder / "transactions.sqlite3").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("SQLite integrity check failed")
        db.row_factory = sqlite3.Row
        stored = db.execute("SELECT * FROM transactions ORDER BY transaction_id")
        for row, record in zip(rows, stored, strict=True):
            if row.model_dump(mode="json") != dict(record):
                raise ValueError(f"SQLite mismatch for {row.transaction_id}")
    return len(rows)
