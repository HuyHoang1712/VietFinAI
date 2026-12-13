"""Reproducible fictional transactions in signed whole VND."""

import csv
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

SEED = 202612
# Relative frequency, typical price in thousands, merchant and purchase pairs.
SHOPS = {
    "Food": (
        40,
        45,
        [("Bếp Mây Gạo", "Cơm trưa"), ("Phở Sen Bấc", "Phở bò"), ("Cà phê Mơ Nâu", "Cà phê sữa")],
    ),
    "Transportation": (
        21,
        40,
        [("Xe Ôm Đom Đóm", "Chuyến xe máy"), ("Trạm Xăng Trăng Non", "Đổ xăng")],
    ),
    "Shopping": (
        14,
        280,
        [("Tiệm Vải Mây Rêu", "Mua áo"), ("Gia Dụng Cam Mộc", "Đồ dùng nhà bếp")],
    ),
    "Entertainment": (
        9,
        110,
        [("Rạp Phim Sóng Ngọc", "Vé xem phim"), ("Sân Cầu Lông Mây Tía", "Thuê sân")],
    ),
    "Healthcare": (
        5,
        180,
        [("Nhà Thuốc Lá Mơ Xanh", "Mua thuốc"), ("Phòng Khám Nắng Mai Hồng", "Khám định kỳ")],
    ),
    "Education": (
        6,
        150,
        [("Nhà Sách Hạt Nắng Tím", "Mua giáo trình"), ("Lớp Học Suối Mây", "Học phí buổi học")],
    ),
    "Other": (
        5,
        65,
        [("Giặt Sấy Mây Bạc", "Giặt quần áo"), ("Tiệm Sửa Khóa Mít Non", "Làm chìa khóa")],
    ),
}
CATEGORIES = set(SHOPS) | {"Utilities"}


class Transaction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    transaction_id: str = Field(pattern=r"^SYN-T[0-9]{6}$")
    user_id: str = Field(pattern=r"^SYN-U[0-9]{3}$")
    transaction_date: date
    amount: int
    currency: Literal["VND"]
    category: str
    merchant: str = Field(min_length=1)
    description: str = Field(min_length=1)
    transaction_type: Literal["expense", "income"]

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        if self.category not in CATEGORIES:
            raise ValueError("Unknown category")
        if not self.amount or (self.amount > 0) != (self.transaction_type == "income"):
            raise ValueError("Invalid amount sign")
        return self


def generate(seed: int = SEED) -> list[Transaction]:
    rng = Random(seed)
    rows = []
    weights = [shop[0] for shop in SHOPS.values()]
    for user in range(1, 21):
        salary = rng.randint(90, 245) * 100_000
        activity = rng.randint(16, 24)
        for month in range(1, 7):
            start = date(2026, month, 1)
            days = (date(2026, month + 1, 1) - start).days
            events = [
                (4, salary, "Other", "Công ty Gốm Mây Lam", "Nhận lương"),
                (
                    rng.randint(9, 14),
                    -rng.randint(230, 950) * 1000,
                    "Utilities",
                    "Điện Nước Sen Mây",
                    "Tiền điện nước",
                ),
            ]
            for category in rng.choices(list(SHOPS), weights, k=activity + rng.randint(-2, 2)):
                _, price, options = SHOPS[category]
                merchant, description = rng.choice(options)
                cost = round(price * min(4, max(0.4, rng.lognormvariate(0, 0.55)))) * 1000
                events.append((rng.randrange(days), -cost, category, merchant, description))
            for offset, amount, category, merchant, description in sorted(events):
                rows.append(
                    Transaction(
                        transaction_id=f"SYN-T{len(rows) + 1:06}",
                        user_id=f"SYN-U{user:03}",
                        transaction_date=start + timedelta(days=offset),
                        amount=amount,
                        currency="VND",
                        category=category,
                        merchant=merchant,
                        description=description,
                        transaction_type="income" if amount > 0 else "expense",
                    )
                )
    return rows


def export(folder: Path, seed: int = SEED) -> None:
    records = [row.model_dump(mode="json") for row in generate(seed)]
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        table = Path(tmp) / "transactions.csv"
        database = Path(tmp) / "transactions.sqlite3"
        with table.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(Transaction.model_fields), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(records)
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("""CREATE TABLE transactions (
                transaction_id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                transaction_date TEXT NOT NULL, amount INTEGER NOT NULL,
                currency TEXT NOT NULL CHECK(currency='VND'), category TEXT NOT NULL,
                merchant TEXT NOT NULL, description TEXT NOT NULL, transaction_type TEXT NOT NULL,
                CHECK((transaction_type='expense' AND amount<0)
                OR (transaction_type='income' AND amount>0))) STRICT""")
            db.executemany(
                "INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?,?)",
                [tuple(record.values()) for record in records],
            )
            db.execute("CREATE INDEX user_date ON transactions(user_id,transaction_date)")
        for file in (table, database):
            file.replace(folder / file.name)
