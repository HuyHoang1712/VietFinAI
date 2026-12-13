import re
import unicodedata
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .ledger import spending


class Answer(BaseModel):
    source: Literal["synthetic_demo"] = "synthetic_demo"
    month: str
    total_vnd: int | None
    by_category_vnd: dict[str, int]
    answer: str


def ask(path: Path, question: str) -> Answer:
    normalized = unicodedata.normalize("NFC", " ".join(question.casefold().split()))
    match = re.fullmatch(
        r"(?:tôi |mình )?(?:đã )?(?:tổng )?chi(?: tiêu)?(?: bao nhiêu)? "
        r"tháng (0?[1-9]|1[0-2])/([0-9]{4})(?: là bao nhiêu| bao nhiêu)?[?.]?",
        normalized,
    )
    if not match:
        raise ValueError("Hãy hỏi theo mẫu “Tôi đã chi bao nhiêu tháng 5/2026?”")

    number, year = match.groups()
    month = f"{year}-{int(number):02}"
    categories = spending(path, month)
    total = sum(categories.values()) if categories else None
    if total is None:
        message = f"Không có giao dịch chi trong tháng {number}/{year}."
    else:
        amount = f"{total:,}".replace(",", ".")
        message = f"Tổng chi tháng {number}/{year} là {amount} đồng."
    return Answer(
        month=month,
        total_vnd=total,
        by_category_vnd=categories,
        answer=f"Dữ liệu mô phỏng. {message}",
    )
