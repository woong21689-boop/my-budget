from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Transaction:
    """거래 내역 1건의 설계도(영수증)"""
    id: str
    type: str  # "income" 또는 "expense"
    date: str  # "YYYY-MM-DD"
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transaction":
        return cls(
            id=str(data["id"]),
            type=str(data["type"]),
            date=str(data["date"]),
            amount=int(data["amount"]),
            category=str(data["category"]),
            memo=str(data.get("memo", "")),
            tags=list(data.get("tags", [])),
        )