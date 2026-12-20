import csv
import heapq
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from budget_app.decorators import BudgetError
from budget_app.models import Transaction
from budget_app.storage import FileStorage


VALID_TYPES = {"income", "expense"}
CSV_HEADERS = ["date", "type", "category", "amount", "memo", "tags"]


class BudgetService:
    """가계부의 모든 핵심 기능(CRUD, 검색, 요약, 예산, 카테고리, CSV)을 처리하는 매니저"""

    def __init__(self, storage: FileStorage) -> None:
        self.storage = storage

    # --------------------------------------------------
    # 입력값 검사 (문지기 역할)
    # --------------------------------------------------
    def validate_date(self, date_str: str) -> str:
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            return date_str
        except ValueError:
            raise BudgetError(
                "날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).",
                "예: 2026-12-20 처럼 입력해 주세요.",
            )

    def validate_month(self, month_str: str) -> str:
        try:
            datetime.strptime(month_str, "%Y-%m")
            return month_str
        except ValueError:
            raise BudgetError(
                "월 형식이 올바르지 않습니다 (YYYY-MM).",
                "예: 2026-12 처럼 입력해 주세요.",
            )

    def validate_type(self, tx_type: str) -> str:
        if tx_type not in VALID_TYPES:
            raise BudgetError(
                f"허용되지 않은 타입입니다: {tx_type}",
                "income(수입) 또는 expense(지출) 중 하나를 입력해 주세요.",
            )
        return tx_type

    def validate_amount(self, amount_val: Any) -> int:
        try:
            amount = int(amount_val)
        except (ValueError, TypeError):
            raise BudgetError("금액은 숫자로 입력해야 합니다.", "예: 15000")
        if amount <= 0:
            raise BudgetError("금액은 0보다 큰 양수여야 합니다.", "예: 15000")
        return amount

    def validate_category(self, category: str) -> str:
        categories = self.storage.load_categories()
        if category not in categories:
            raise BudgetError(
                f"등록되지 않은 카테고리입니다: {category}",
                f"사용 가능한 카테고리: {', '.join(categories)} (추가하려면 category add 사용)",
            )
        return category

    # --------------------------------------------------
    # 1. 거래 추가 (add)
    # --------------------------------------------------
    def add_transaction(
        self,
        date: str,
        tx_type: str,
        category: str,
        amount: Any,
        memo: str = "",
        tags: list[str] | None = None,
    ) -> Transaction:
        valid_date = self.validate_date(date)
        valid_type = self.validate_type(tx_type)
        valid_cat = self.validate_category(category)
        valid_amount = self.validate_amount(amount)
        clean_tags = [t.strip() for t in (tags or []) if t.strip()]

        tx = Transaction(
            id=self.storage.generate_next_id(),
            type=valid_type,
            date=valid_date,
            amount=valid_amount,
            category=valid_cat,
            memo=memo.strip(),
            tags=clean_tags,
        )
        self.storage.append_transaction(tx)
        return tx

    # --------------------------------------------------
    # 2. 거래 목록 (list) - 제너레이터 스트리밍으로 최신 N개 추출
    # --------------------------------------------------
    def list_transactions(self, limit: int = 10) -> list[Transaction]:
        if limit <= 0:
            raise BudgetError("--limit 값은 1 이상이어야 합니다.", "예: --limit 10")
        # 파일 전체를 정렬하지 않고, 스트리밍하면서 최신순 상위 N개만 유지!
        return heapq.nlargest(
            limit,
            self.storage.stream_transactions(),
            key=lambda tx: (tx.date, tx.id),
        )

    # --------------------------------------------------
    # 3. 거래 검색 (search) - 제너레이터 필터링 유지
    # --------------------------------------------------
    def _filter_stream(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        category: str | None = None,
        tx_type: str | None = None,
        keyword: str | None = None,
        tag: str | None = None,
    ) -> Iterator[Transaction]:
        if date_from:
            self.validate_date(date_from)
        if date_to:
            self.validate_date(date_to)
        if tx_type:
            self.validate_type(tx_type)

        for tx in self.storage.stream_transactions():
            if date_from and tx.date < date_from:
                continue
            if date_to and tx.date > date_to:
                continue
            if category and tx.category != category:
                continue
            if tx_type and tx.type != tx_type:
                continue
            if keyword and keyword.lower() not in tx.memo.lower():
                continue
            if tag and tag not in tx.tags:
                continue
            yield tx

    def search_transactions(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        category: str | None = None,
        tx_type: str | None = None,
        keyword: str | None = None,
        tag: str | None = None,
    ) -> list[Transaction]:
        matched = self._filter_stream(date_from, date_to, category, tx_type, keyword, tag)
        return sorted(matched, key=lambda tx: (tx.date, tx.id), reverse=True)

    # --------------------------------------------------
    # 4. 월별 요약 (summary) + 예산 경고
    # --------------------------------------------------
    def get_monthly_summary(self, month: str, top_n: int = 3) -> dict[str, Any]:
        valid_month = self.validate_month(month)
        total_income = 0
        total_expense = 0
        expense_by_cat: dict[str, int] = defaultdict(int)
        count = 0

        for tx in self.storage.stream_transactions():
            if not tx.date.startswith(valid_month):
                continue
            count += 1
            if tx.type == "income":
                total_income += tx.amount
            else:
                total_expense += tx.amount
                expense_by_cat[tx.category] += tx.amount

        top_categories = sorted(
            expense_by_cat.items(), key=lambda x: x[1], reverse=True
        )[:top_n]

        budgets = self.storage.load_budgets()
        budget_amount = budgets.get(valid_month)

        return {
            "month": valid_month,
            "count": count,
            "total_income": total_income,
            "total_expense": total_expense,
            "balance": total_income - total_expense,
            "top_categories": top_categories,
            "budget": budget_amount,
        }

    # --------------------------------------------------
    # 5. 예산 설정/조회 (budget)
    # --------------------------------------------------
    def set_budget(self, month: str, amount: Any) -> tuple[str, int]:
        valid_month = self.validate_month(month)
        valid_amount = self.validate_amount(amount)
        budgets = self.storage.load_budgets()
        budgets[valid_month] = valid_amount
        self.storage.save_budgets(budgets)
        return valid_month, valid_amount

    def list_budgets(self) -> dict[str, int]:
        return self.storage.load_budgets()

    # --------------------------------------------------
    # 6. 카테고리 관리 (category add/list/remove)
    # --------------------------------------------------
    def list_categories(self) -> list[str]:
        return self.storage.load_categories()

    def add_category(self, name: str) -> str:
        clean_name = name.strip()
        if not clean_name:
            raise BudgetError("카테고리 이름은 비어 있을 수 없습니다.")
        categories = self.storage.load_categories()
        if clean_name in categories:
            raise BudgetError(f"이미 존재하는 카테고리입니다: {clean_name}")
        categories.append(clean_name)
        self.storage.save_categories(categories)
        return clean_name

    def remove_category(self, name: str) -> str:
        categories = self.storage.load_categories()
        if name not in categories:
            raise BudgetError(
                f"존재하지 않는 카테고리입니다: {name}",
                "category list 명령어로 등록된 카테고리를 확인해 주세요.",
            )
        # 사용 중인 거래 내역이 있으면 삭제 막기!
        for tx in self.storage.stream_transactions():
            if tx.category == name:
                raise BudgetError(
                    f"'{name}' 카테고리를 사용 중인 거래 내역이 있어 삭제할 수 없습니다.",
                    "해당 거래의 카테고리를 먼저 수정(update)하거나 삭제(delete)해 주세요.",
                )
        categories.remove(name)
        self.storage.save_categories(categories)
        return name

    # --------------------------------------------------
    # 7. 거래 수정 (update - 옵션 기반)
    # --------------------------------------------------
    def update_transaction(
        self,
        tx_id: str,
        date: str | None = None,
        tx_type: str | None = None,
        category: str | None = None,
        amount: Any | None = None,
        memo: str | None = None,
        tags: list[str] | None = None,
    ) -> Transaction:
        updated_tx: Transaction | None = None
        new_list: list[Transaction] = []

        for tx in self.storage.stream_transactions():
            if tx.id == tx_id:
                updated_tx = Transaction(
                    id=tx.id,
                    date=self.validate_date(date) if date is not None else tx.date,
                    type=self.validate_type(tx_type) if tx_type is not None else tx.type,
                    category=self.validate_category(category) if category is not None else tx.category,
                    amount=self.validate_amount(amount) if amount is not None else tx.amount,
                    memo=memo.strip() if memo is not None else tx.memo,
                    tags=[t.strip() for t in tags if t.strip()] if tags is not None else tx.tags,
                )
                new_list.append(updated_tx)
            else:
                new_list.append(tx)

        if updated_tx is None:
            raise BudgetError(
                f"존재하지 않는 거래 ID입니다: {tx_id}",
                "list 명령어로 정확한 거래 ID를 확인해 주세요.",
            )

        self.storage.rewrite_transactions(iter(new_list))
        return updated_tx

    # --------------------------------------------------
    # 8. 거래 삭제 (delete)
    # --------------------------------------------------
    def delete_transaction(self, tx_id: str) -> str:
        found = False
        new_list: list[Transaction] = []

        for tx in self.storage.stream_transactions():
            if tx.id == tx_id:
                found = True
                continue
            new_list.append(tx)

        if not found:
            raise BudgetError(
                f"존재하지 않는 거래 ID입니다: {tx_id}",
                "list 명령어로 정확한 거래 ID를 확인해 주세요.",
            )

        self.storage.rewrite_transactions(iter(new_list))
        return tx_id

    # --------------------------------------------------
    # 9 & 10. CSV 내보내기(export) / 가져오기(import)
    # --------------------------------------------------
    def export_csv(
        self,
        out_path: str,
        month: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> int:
        if not month and not (date_from and date_to):
            raise BudgetError(
                "export는 --month 또는 --from과 --to 조건이 필수입니다.",
                "예: export --out out.csv --month 2026-12",
            )

        if month:
            self.validate_month(month)
            stream = (
                tx for tx in self.storage.stream_transactions()
                if tx.date.startswith(month)
            )
        else:
            stream = self._filter_stream(date_from=date_from, date_to=date_to)

        count = 0
        path = Path(out_path)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_HEADERS)
            for tx in stream:
                writer.writerow([
                    tx.date,
                    tx.type,
                    tx.category,
                    tx.amount,
                    tx.memo,
                    ",".join(tx.tags),
                ])
                count += 1
        return count

    def import_csv(self, src_path: str) -> tuple[int, int]:
        path = Path(src_path)
        if not path.exists():
            raise BudgetError(
                f"CSV 파일을 찾을 수 없습니다: {src_path}",
                "파일 경로와 이름을 다시 확인해 주세요.",
            )

        imported = 0
        skipped = 0
        with path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    raw_tags = row.get("tags", "") or ""
                    tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
                    self.add_transaction(
                        date=(row.get("date") or "").strip(),
                        tx_type=(row.get("type") or "").strip(),
                        category=(row.get("category") or "").strip(),
                        amount=(row.get("amount") or "").strip(),
                        memo=(row.get("memo") or "").strip(),
                        tags=tags,
                    )
                    imported += 1
                except BudgetError:
                    skipped += 1
        return imported, skipped