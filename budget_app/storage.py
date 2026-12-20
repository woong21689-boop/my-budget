import json
import os
from pathlib import Path
from typing import Iterator

from budget_app.decorators import BudgetError
from budget_app.models import Transaction


DEFAULT_CATEGORIES = ["food", "transport", "rent", "salary", "etc"]


class FileStorage:
    """3개의 JSONL 파일(transactions, categories, budgets)을 관리하는 창고 관리자"""

    def __init__(self, data_dir: str = "./data") -> None:
        self.data_dir = Path(data_dir)
        self.tx_file = self.data_dir / "transactions.jsonl"
        self.cat_file = self.data_dir / "categories.jsonl"
        self.budget_file = self.data_dir / "budgets.jsonl"
        self._init_storage()

    def _init_storage(self) -> None:
        """저장 폴더와 파일 3개가 없으면 자동으로 생성 (초기 실행 처리)"""
        self.data_dir.mkdir(parents=True, exist_ok=True)

        if not self.tx_file.exists():
            self.tx_file.touch()

        if not self.cat_file.exists():
            self._save_categories(DEFAULT_CATEGORIES)

        if not self.budget_file.exists():
            self.budget_file.touch()

    # --------------------------------------------------
    # 1. 거래 내역 (transactions.jsonl) - 제너레이터 스트리밍!
    # --------------------------------------------------
    def stream_transactions(self) -> Iterator[Transaction]:
        """파일을 한 번에 다 읽지 않고, 한 줄씩(yield) 꺼내주는 제너레이터"""
        try:
            with self.tx_file.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    data = json.loads(line)
                    yield Transaction.from_dict(data)
        except (OSError, json.JSONDecodeError) as e:
            raise BudgetError(
                f"거래 내역 파일을 읽는 중 문제가 발생했습니다: {e}",
                "data/transactions.jsonl 파일이 손상되지 않았는지 확인해 주세요.",
            )

    def append_transaction(self, tx: Transaction) -> None:
        """새 거래 1건을 파일 맨 끝에 추가"""
        with self.tx_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(tx.to_dict(), ensure_ascii=False) + "\n")

    def rewrite_transactions(self, transactions: Iterator[Transaction]) -> None:
        """수정/삭제 시 임시 파일에 먼저 쓴 뒤 원자적으로 교체 (데이터 보호!)"""
        tmp_file = self.tx_file.with_suffix(".jsonl.tmp")
        try:
            with tmp_file.open("w", encoding="utf-8") as f:
                for tx in transactions:
                    f.write(json.dumps(tx.to_dict(), ensure_ascii=False) + "\n")
            os.replace(tmp_file, self.tx_file)
        except OSError as e:
            if tmp_file.exists():
                tmp_file.unlink()
            raise BudgetError(f"파일 저장 중 오류가 발생했습니다: {e}")

    def generate_next_id(self) -> str:
        """기존 거래 중 가장 큰 번호를 찾아 다음 ID(예: TX-000001) 생성"""
        max_num = 0
        for tx in self.stream_transactions():
            if tx.id.startswith("TX-"):
                try:
                    num = int(tx.id.split("-")[1])
                    if num > max_num:
                        max_num = num
                except ValueError:
                    continue
        return f"TX-{max_num + 1:06d}"

    # --------------------------------------------------
    # 2. 카테고리 (categories.jsonl)
    # --------------------------------------------------
    def load_categories(self) -> list[str]:
        categories: list[str] = []
        with self.cat_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    data = json.loads(line)
                    categories.append(str(data["name"]))
        return categories

    def _save_categories(self, categories: list[str]) -> None:
        tmp_file = self.cat_file.with_suffix(".jsonl.tmp")
        with tmp_file.open("w", encoding="utf-8") as f:
            for name in categories:
                f.write(json.dumps({"name": name}, ensure_ascii=False) + "\n")
        os.replace(tmp_file, self.cat_file)

    def save_categories(self, categories: list[str]) -> None:
        self._save_categories(categories)

    # --------------------------------------------------
    # 3. 월별 예산 (budgets.jsonl)
    # --------------------------------------------------
    def load_budgets(self) -> dict[str, int]:
        budgets: dict[str, int] = {}
        with self.budget_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    data = json.loads(line)
                    budgets[str(data["month"])] = int(data["amount"])
        return budgets

    def save_budgets(self, budgets: dict[str, int]) -> None:
        tmp_file = self.budget_file.with_suffix(".jsonl.tmp")
        with tmp_file.open("w", encoding="utf-8") as f:
            for month, amount in sorted(budgets.items()):
                f.write(
                    json.dumps({"month": month, "amount": amount}, ensure_ascii=False) + "\n"
                )
        os.replace(tmp_file, self.budget_file)