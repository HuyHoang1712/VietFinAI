import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from pydantic import ValidationError

from vietfin_ai.datasets.synthetic import Transaction, export, generate
from vietfin_ai.datasets.validation import documents, validate

DATA = Path(__file__).resolve().parents[2] / "data"


def test_seed_and_variation():
    rows = generate(42)
    assert rows == generate(42)
    assert rows != generate(43)
    assert len({r.user_id for r in rows}) == 20
    assert len({r.transaction_date for r in rows}) > 100
    assert len({r.amount for r in rows}) > 100


@pytest.mark.parametrize(
    "field,value",
    [
        ("currency", "USD"),
        ("amount", 0),
        ("transaction_date", "2026-02-30"),
        ("user_id", "unknown"),
        ("merchant", " "),
        ("category", "Invalid"),
    ],
)
def test_invalid_transaction(field, value):
    row = generate()[0].model_dump()
    with pytest.raises(ValidationError):
        Transaction.model_validate({**row, field: value})


def test_roundtrip_and_tampering(tmp_path):
    export(tmp_path, 17)
    assert validate(tmp_path, 17) >= 2000
    with closing(sqlite3.connect(tmp_path / "transactions.sqlite3")) as db, db:
        db.execute("UPDATE transactions SET amount=amount*2 WHERE transaction_id='SYN-T000001'")
    with pytest.raises(ValueError, match="SQLite mismatch"):
        validate(tmp_path, 17)
    export(tmp_path, 17)
    csv = tmp_path / "transactions.csv"
    csv.write_text(csv.read_text().replace("SYN-T000001", "SYN-T000002"))
    with pytest.raises(ValueError, match="duplicate"):
        validate(tmp_path, 17)


def test_demo_documents(tmp_path):
    file = DATA / "documents/demo.jsonl"
    assert len(documents(file)) == 7
    invalid = tmp_path / "invalid.jsonl"
    invalid.write_text(file.read_text().replace("Minh họa hư cấu", "Thông báo", 1))
    with pytest.raises(ValidationError):
        documents(invalid)
    invalid.write_text(file.read_text().replace("demo-faq", "demo-terms"))
    with pytest.raises(ValueError, match="Duplicate"):
        documents(invalid)


def test_shipped_exports():
    assert validate(DATA / "synthetic_transactions") >= 2000
