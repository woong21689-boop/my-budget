import argparse
import sys
from typing import Sequence

from budget_app.decorators import BudgetError, handle_errors_and_log
from budget_app.models import Transaction
from budget_app.service import BudgetService
from budget_app.storage import FileStorage


def print_transactions(transactions: list[Transaction]) -> None:
    """거래 목록을 보기 좋게 한 줄씩 출력하는 도우미 함수"""
    if not transactions:
        print("표시할 거래 내역이 없습니다.")
        return

    for tx in transactions:
        tags_str = f" | #{', #'.join(tx.tags)}" if tx.tags else ""
        print(
            f"{tx.id} | {tx.date} | {tx.type:<7} | {tx.category:<10} | "
            f"{tx.amount:>10,}원 | {tx.memo}{tags_str}"
        )


def build_parser() -> argparse.ArgumentParser:
    """모든 명령어와 옵션을 등록하는 안내 데스크 설정"""
    parser = argparse.ArgumentParser(
        prog="python -m budget_app",
        description="나만의 콘솔 가계부 프로그램",
    )
    parser.add_argument(
        "--data-dir",
        default="./data",
        help="데이터 저장 폴더 경로 (기본값: ./data)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # 1. add (대화형 입력)
    subparsers.add_parser("add", help="새 거래 내역 추가 (대화형)")

    # 2. list
    list_p = subparsers.add_parser("list", help="최신순 거래 목록 조회")
    list_p.add_argument("--limit", type=int, default=10, help="출력할 개수 (기본값: 10)")

    # 3. search
    search_p = subparsers.add_parser("search", help="조건별 거래 검색")
    search_p.add_argument("--from", dest="date_from", help="시작 날짜 (YYYY-MM-DD)")
    search_p.add_argument("--to", dest="date_to", help="종료 날짜 (YYYY-MM-DD)")
    search_p.add_argument("--category", help="카테고리명")
    search_p.add_argument("--type", dest="tx_type", help="타입 (income/expense)")
    search_p.add_argument("--q", dest="keyword", help="메모 검색어")
    search_p.add_argument("--tag", help="태그 검색")

    # 4. summary
    sum_p = subparsers.add_parser("summary", help="월별 수입/지출 요약 및 예산 확인")
    sum_p.add_argument("--month", required=True, help="조회할 월 (YYYY-MM)")
    sum_p.add_argument("--top", type=int, default=3, help="지출 TOP N (기본값: 3)")

    # 5. budget
    budget_p = subparsers.add_parser("budget", help="월별 예산 설정 및 조회")
    budget_sub = budget_p.add_subparsers(dest="budget_cmd", required=True)

    b_set = budget_sub.add_parser("set", help="월 예산 설정")
    b_set.add_argument("--month", required=True, help="대상 월 (YYYY-MM)")
    b_set.add_argument("--amount", required=True, help="예산 금액 (양수)")

    budget_sub.add_parser("list", help="설정된 월별 예산 목록 조회")

    # 6. category
    cat_p = subparsers.add_parser("category", help="카테고리 관리 (add/list/remove)")
    cat_sub = cat_p.add_subparsers(dest="cat_cmd", required=True)

    c_add = cat_sub.add_parser("add", help="카테고리 추가")
    c_add.add_argument("--name", help="추가할 카테고리명 (생략 시 대화형 입력)")

    cat_sub.add_parser("list", help="등록된 카테고리 목록 조회")

    c_rm = cat_sub.add_parser("remove", help="카테고리 삭제")
    c_rm.add_argument("--name", help="삭제할 카테고리명 (생략 시 대화형 입력)")

    # 7. update (옵션 기반 고정)
    upd_p = subparsers.add_parser("update", help="기존 거래 수정 (옵션 기반)")
    upd_p.add_argument("--id", required=True, help="수정할 거래 ID (예: TX-000001)")
    upd_p.add_argument("--date", help="수정할 날짜 (YYYY-MM-DD)")
    upd_p.add_argument("--type", dest="tx_type", help="수정할 타입 (income/expense)")
    upd_p.add_argument("--category", help="수정할 카테고리")
    upd_p.add_argument("--amount", help="수정할 금액")
    upd_p.add_argument("--memo", help="수정할 메모")
    upd_p.add_argument("--tags", help="수정할 태그 (쉼표로 구분)")

    # 8. delete
    del_p = subparsers.add_parser("delete", help="거래 삭제")
    del_p.add_argument("--id", required=True, help="삭제할 거래 ID")

    # 9. export
    exp_p = subparsers.add_parser("export", help="거래 내역을 CSV로 내보내기")
    exp_p.add_argument("--out", required=True, help="저장할 CSV 파일 경로")
    exp_p.add_argument("--month", help="내보낼 월 (YYYY-MM)")
    exp_p.add_argument("--from", dest="date_from", help="시작 날짜 (YYYY-MM-DD)")
    exp_p.add_argument("--to", dest="date_to", help="종료 날짜 (YYYY-MM-DD)")

    # 10. import
    imp_p = subparsers.add_parser("import", help="CSV 파일에서 거래 일괄 가져오기")
    imp_p.add_argument("--from", dest="src_path", required=True, help="가져올 CSV 파일 경로")

    return parser


@handle_errors_and_log
def run_cli(argv: Sequence[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    storage = FileStorage(data_dir=args.data_dir)
    service = BudgetService(storage)

    # 1. add
    if args.command == "add":
        date = input("날짜(YYYY-MM-DD): ").strip()
        service.validate_date(date)

        tx_type = input("타입(income/expense): ").strip()
        service.validate_type(tx_type)

        categories = service.list_categories()
        print(f"사용 가능한 카테고리: {', '.join(categories)}")
        category = input("카테고리: ").strip()
        service.validate_category(category)

        amount = input("금액(양수): ").strip()
        service.validate_amount(amount)

        memo = input("메모(선택): ").strip()
        raw_tags = input("태그(쉼표로 구분, 없으면 엔터): ").strip()
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()]

        tx = service.add_transaction(date, tx_type, category, amount, memo, tags)
        print(f"[저장 완료] id={tx.id}")

    # 2. list
    elif args.command == "list":
        txs = service.list_transactions(limit=args.limit)
        print_transactions(txs)

    # 3. search
    elif args.command == "search":
        txs = service.search_transactions(
            date_from=args.date_from,
            date_to=args.date_to,
            category=args.category,
            tx_type=args.tx_type,
            keyword=args.keyword,
            tag=args.tag,
        )
        print_transactions(txs)

    # 4. summary
    elif args.command == "summary":
        result = service.get_monthly_summary(month=args.month, top_n=args.top)
        if result["count"] == 0:
            print(f"[{result['month']}] 데이터 없음")
            return

        print(f"=== {result['month']} 월별 요약 ===")
        print(f"총 수입: {result['total_income']:,}원")
        print(f"총 지출: {result['total_expense']:,}원")
        print(f"잔액: {result['balance']:,}원")

        if result["budget"] is not None:
            budget = result["budget"]
            usage_pct = (result["total_expense"] / budget) * 100
            print(f"예산: {budget:,}원 (사용률 {usage_pct:.1f}%)")
            if result["total_expense"] > budget:
                over = result["total_expense"] - budget
                print(f"[경고] 예산을 {over:,}원 초과했습니다!")

        print(f"\n지출 TOP {args.top}")
        if not result["top_categories"]:
            print("- 지출 내역이 없습니다.")
        else:
            for idx, (cat, amt) in enumerate(result["top_categories"], start=1):
                print(f"{idx}) {cat} {amt:,}원")

    # 5. budget
    elif args.command == "budget":
        if args.budget_cmd == "set":
            month, amount = service.set_budget(args.month, args.amount)
            print(f"[저장 완료] {month} 예산 {amount:,}원")
        elif args.budget_cmd == "list":
            budgets = service.list_budgets()
            if not budgets:
                print("설정된 예산이 없습니다.")
            else:
                for month, amount in budgets.items():
                    print(f"- {month}: {amount:,}원")

    # 6. category
    elif args.command == "category":
        if args.cat_cmd == "add":
            name = args.name if args.name else input("카테고리명: ").strip()
            added = service.add_category(name)
            print(f"[저장 완료] category={added}")
        elif args.cat_cmd == "list":
            for cat in service.list_categories():
                print(f"- {cat}")
        elif args.cat_cmd == "remove":
            name = args.name if args.name else input("삭제할 카테고리명: ").strip()
            removed = service.remove_category(name)
            print(f"[삭제 완료] category={removed}")

    # 7. update
    elif args.command == "update":
        tags = (
            [t.strip() for t in args.tags.split(",") if t.strip()]
            if args.tags is not None
            else None
        )
        tx = service.update_transaction(
            tx_id=args.id,
            date=args.date,
            tx_type=args.tx_type,
            category=args.category,
            amount=args.amount,
            memo=args.memo,
            tags=tags,
        )
        print(f"[수정 완료] id={tx.id}")

    # 8. delete
    elif args.command == "delete":
        deleted_id = service.delete_transaction(args.id)
        print(f"[삭제 완료] id={deleted_id}")

    # 9. export
    elif args.command == "export":
        count = service.export_csv(
            out_path=args.out,
            month=args.month,
            date_from=args.date_from,
            date_to=args.date_to,
        )
        print(f"[완료] {args.out} ({count} records)")

    # 10. import
    elif args.command == "import":
        imported, skipped = service.import_csv(args.src_path)
        print(f"[완료] imported={imported}, skipped={skipped}")


def main() -> None:
    run_cli(sys.argv[1:])