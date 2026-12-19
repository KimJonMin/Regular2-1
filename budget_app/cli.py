"""CLI(명령줄 화면) 계층: 사용자와 대화하는 '안내 데스크'.

하는 일은 딱 세 가지입니다.
1) 명령과 옵션 해석 (argparse)  예: list --limit 3
2) 대화형 입력 받기 (input)      예: add 실행 시 날짜 → 타입 → 카테고리 ...
3) 결과를 보기 좋게 출력          예: [저장 완료] id=TX-000012

계산이나 파일 처리는 직접 하지 않고 서비스(BudgetService)에 맡깁니다.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn, TypeVar

from .decorators import handle_errors, log_execution, measure_time
from .errors import DataFileError, ValidationError
from .formatter import format_table, format_transactions, won
from .models import RecurringRule, SearchCriteria
from .services import CSV_COLUMNS, BudgetService
from .validators import (
    parse_amount,
    parse_date,
    parse_month,
    parse_positive_int,
    parse_tags,
    parse_type,
)

PROG = "python -m budget_app"
DEFAULT_DATA_DIR = "data"  # 기본 저장 폴더: 실행한 위치의 ./data
DEFAULT_LIST_LIMIT = 10  # list 기본 출력 건수
DEFAULT_TOP = 3  # summary 기본 TOP N
LOG_FILE = "app.log"

T = TypeVar("T")
Handler = Callable[[argparse.Namespace, BudgetService], int]


# ====================================================================== argparse 설정
class KoreanArgumentParser(argparse.ArgumentParser):
    """옵션을 잘못 썼을 때 영어 오류 대신 '[오류] / [힌트]' 형식으로 안내한다."""

    def error(self, message: str) -> NoReturn:
        print(f"[오류] 명령 또는 옵션이 올바르지 않습니다: {message}", file=sys.stderr)
        print(f"[힌트] {self.prog} --help 로 사용법을 확인하세요.", file=sys.stderr)
        raise SystemExit(2)  # 사용법 오류는 종료 코드 2 (리눅스 관례)


def build_parser() -> KoreanArgumentParser:
    """모든 명령과 옵션을 정의한다. 각 명령은 --help 로 사용법이 출력된다."""
    # 공통 옵션(--data-dir)을 모든 하위 명령에도 붙이기 위한 '부모 파서'
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-dir", default=argparse.SUPPRESS, metavar="폴더",
                        help=f"저장 폴더 (기본: ./{DEFAULT_DATA_DIR})")

    parser = KoreanArgumentParser(
        prog=PROG, parents=[common],
        description="나만의 용돈 기입장 - 파일에 저장되는 콘솔 가계부",
        epilog="예: python -m budget_app add  /  python -m budget_app list --limit 5",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>", parser_class=KoreanArgumentParser)

    def add_cmd(name: str, help_text: str, handler: Handler) -> argparse.ArgumentParser:
        p = sub.add_parser(name, parents=[common], help=help_text, description=help_text)
        p.set_defaults(handler=handler)
        return p

    # 1. add ---------------------------------------------------------------
    add_cmd("add", "거래 추가 (대화형 입력: 날짜, 타입, 카테고리, 금액, 메모, 태그)", cmd_add)

    # 2. list --------------------------------------------------------------
    p = add_cmd("list", "거래 목록 (최신순)", cmd_list)
    p.add_argument("--limit", default=DEFAULT_LIST_LIMIT, metavar="N",
                   help=f"출력 건수 (기본 {DEFAULT_LIST_LIMIT})")

    # 3. search ------------------------------------------------------------
    p = add_cmd("search", "조건 검색 (최신순, 조건은 AND로 결합)", cmd_search)
    add_period_options(p)
    p.add_argument("--category", metavar="이름", help="카테고리")
    p.add_argument("--type", metavar="income|expense", help="거래 타입")
    p.add_argument("-q", "--q", dest="keyword", metavar="키워드", help="메모에 포함된 글자")
    p.add_argument("--tag", metavar="태그", help="태그 1개")
    p.add_argument("--limit", default=None, metavar="N", help="최대 출력 건수 (기본: 전부)")

    # 4. summary -----------------------------------------------------------
    p = add_cmd("summary", "월별 요약 (총수입/총지출/잔액, 지출 TOP N, 예산 사용률)", cmd_summary)
    p.add_argument("--month", required=True, metavar="YYYY-MM", help="요약할 달")
    p.add_argument("--top", default=DEFAULT_TOP, metavar="N", help=f"지출 상위 카테고리 수 (기본 {DEFAULT_TOP})")

    # 5. budget set / list -------------------------------------------------
    p = add_cmd("budget", "월 예산 설정/조회", cmd_help_of_group)
    bsub = p.add_subparsers(dest="action", metavar="<action>", parser_class=KoreanArgumentParser)
    bp = bsub.add_parser("set", parents=[common], help="월 예산 저장", description="월 예산 저장")
    bp.add_argument("--month", required=True, metavar="YYYY-MM")
    bp.add_argument("--amount", required=True, metavar="금액")
    bp.set_defaults(handler=cmd_budget_set)
    bp = bsub.add_parser("list", parents=[common], help="저장된 예산 목록", description="저장된 예산 목록")
    bp.set_defaults(handler=cmd_budget_list)

    # 6. category add / list / remove --------------------------------------
    p = add_cmd("category", "카테고리 관리", cmd_help_of_group)
    csub = p.add_subparsers(dest="action", metavar="<action>", parser_class=KoreanArgumentParser)
    cp = csub.add_parser("add", parents=[common], help="카테고리 추가 (--name 없으면 대화형)",
                         description="카테고리 추가 (--name 없으면 대화형)")
    cp.add_argument("--name", metavar="이름")
    cp.set_defaults(handler=cmd_category_add)
    cp = csub.add_parser("list", parents=[common], help="카테고리 목록", description="카테고리 목록")
    cp.set_defaults(handler=cmd_category_list)
    cp = csub.add_parser("remove", parents=[common], help="카테고리 삭제 (사용 중이면 --replace 필요)",
                         description="카테고리 삭제. 사용 중인 카테고리는 막고, --replace 로 대체 카테고리를 주면 옮긴 뒤 삭제")
    cp.add_argument("--name", required=True, metavar="이름")
    cp.add_argument("--replace", metavar="대체카테고리", help="사용 중인 거래를 옮길 카테고리")
    cp.set_defaults(handler=cmd_category_remove)

    # 7. update (옵션 방식으로 고정) ---------------------------------------
    p = add_cmd("update", "거래 수정 (옵션 방식: 바꿀 항목만 옵션으로 지정)", cmd_update)
    p.add_argument("--id", required=True, metavar="TX-000001")
    p.add_argument("--date", metavar="YYYY-MM-DD")
    p.add_argument("--type", metavar="income|expense")
    p.add_argument("--category", metavar="이름")
    p.add_argument("--amount", metavar="금액")
    p.add_argument("--memo", metavar="메모")
    p.add_argument("--tags", metavar="태그1,태그2", help='쉼표 구분. 빈 값("")이면 태그 지움')

    # 8. delete ------------------------------------------------------------
    p = add_cmd("delete", "거래 삭제", cmd_delete)
    p.add_argument("--id", required=True, metavar="TX-000001")

    # 9. import / export ---------------------------------------------------
    p = add_cmd("import", "CSV 가져오기 (헤더: " + ",".join(CSV_COLUMNS) + ")", cmd_import)
    p.add_argument("--from", dest="src", required=True, metavar="CSV파일")
    p = add_cmd("export", "CSV 내보내기 (--month 또는 --from/--to 중 하나 이상 필수)", cmd_export)
    p.add_argument("--out", required=True, metavar="CSV파일")
    p.add_argument("--month", metavar="YYYY-MM")
    add_period_options(p)

    # 보너스: backup / recurring --------------------------------------------
    add_cmd("backup", "(보너스) 저장 파일을 타임스탬프 폴더로 백업", cmd_backup)
    p = add_cmd("recurring", "(보너스) 반복 내역 관리", cmd_help_of_group)
    rsub = p.add_subparsers(dest="action", metavar="<action>", parser_class=KoreanArgumentParser)
    rp = rsub.add_parser("add", parents=[common], help="반복 규칙 추가", description="반복 규칙 추가")
    rp.add_argument("--name", required=True, metavar="이름")
    rp.add_argument("--type", required=True, metavar="income|expense")
    rp.add_argument("--category", required=True, metavar="이름")
    rp.add_argument("--amount", required=True, metavar="금액")
    rp.add_argument("--day", required=True, metavar="1-28")
    rp.add_argument("--memo", default="", metavar="메모")
    rp.set_defaults(handler=cmd_recurring_add)
    rp = rsub.add_parser("list", parents=[common], help="반복 규칙 목록", description="반복 규칙 목록")
    rp.set_defaults(handler=cmd_recurring_list)
    rp = rsub.add_parser("remove", parents=[common], help="반복 규칙 삭제", description="반복 규칙 삭제")
    rp.add_argument("--name", required=True, metavar="이름")
    rp.set_defaults(handler=cmd_recurring_remove)
    rp = rsub.add_parser("apply", parents=[common], help="해당 월 거래 자동 생성", description="해당 월 거래 자동 생성")
    rp.add_argument("--month", required=True, metavar="YYYY-MM")
    rp.set_defaults(handler=cmd_recurring_apply)

    return parser


def add_period_options(p: argparse.ArgumentParser) -> None:
    # 'from'은 파이썬 예약어라 dest(저장 이름)를 date_from 으로 바꾼다.
    p.add_argument("--from", dest="date_from", metavar="YYYY-MM-DD", help="시작 날짜(포함)")
    p.add_argument("--to", dest="date_to", metavar="YYYY-MM-DD", help="끝 날짜(포함)")


# ====================================================================== 대화형 입력 도우미
def ask(prompt: str, parse: Callable[[str], T]) -> T:
    """올바른 값이 들어올 때까지 다시 묻는다. (입력 검증 → 재입력 요구)"""
    while True:
        raw = input(prompt)
        try:
            return parse(raw)
        except ValidationError as exc:
            print(f"[오류] {exc.message}")
            if exc.hint:
                print(f"[힌트] {exc.hint}")


def print_notes(notes: Sequence[str]) -> None:
    for note in notes:
        print(f"[안내] {note}")


# ====================================================================== 명령 처리 함수
# 각 함수는 (옵션, 서비스)를 받아 종료 코드(int)를 돌려준다.
# @log_execution, @measure_time 데코레이터가 공통 기록을 대신 해 준다.

@log_execution
@measure_time
def cmd_add(args: argparse.Namespace, svc: BudgetService) -> int:
    categories = svc.list_categories()
    print(f"(등록된 카테고리: {', '.join(categories)})")
    date = ask("날짜(YYYY-MM-DD): ", parse_date)
    tx_type = ask("타입(income/expense): ", parse_type)
    category = ask("카테고리: ", lambda s: svc.require_category(s.strip()))
    amount = ask("금액(양수): ", parse_amount)
    memo = input("메모(선택): ")
    tags = parse_tags(input("태그(쉼표로 구분, 없으면 엔터): "))
    tx = svc.add_transaction(date, tx_type, category, amount, memo, tags)
    print(f"[저장 완료] id={tx.id}")
    return 0


@log_execution
@measure_time
def cmd_list(args: argparse.Namespace, svc: BudgetService) -> int:
    limit = parse_positive_int(args.limit, "--limit")
    txs = svc.list_transactions(limit)
    if not txs:
        print("[안내] 저장된 거래가 없습니다. python -m budget_app add 로 추가하세요.")
        return 0
    print(format_transactions(txs))
    print(f"(최신순 {len(txs)}건)")
    return 0


def build_criteria(args: argparse.Namespace) -> SearchCriteria:
    """옵션 값들을 검증해 SearchCriteria로 묶는다."""
    return SearchCriteria(
        date_from=parse_date(args.date_from) if getattr(args, "date_from", None) else None,
        date_to=parse_date(args.date_to) if getattr(args, "date_to", None) else None,
        category=getattr(args, "category", None),
        type=parse_type(args.type) if getattr(args, "type", None) else None,
        keyword=getattr(args, "keyword", None),
        tag=getattr(args, "tag", None),
    )


@log_execution
@measure_time
def cmd_search(args: argparse.Namespace, svc: BudgetService) -> int:
    criteria = build_criteria(args)
    limit = parse_positive_int(args.limit, "--limit") if args.limit else None
    txs = svc.search(criteria, limit)
    if not txs:
        print("[안내] 조건에 맞는 거래가 없습니다.")
        return 0
    print(format_transactions(txs))
    print(f"(검색 결과 {len(txs)}건, 최신순)")
    return 0


@log_execution
@measure_time
def cmd_summary(args: argparse.Namespace, svc: BudgetService) -> int:
    month = parse_month(args.month)
    top = parse_positive_int(args.top, "--top")
    s = svc.summarize_month(month, top)
    print(f"[{month} 요약]")
    if s.count == 0:
        print("데이터 없음 (이 달에 저장된 거래가 없습니다)")
        if s.budget is not None:
            print(f"예산: {won(s.budget)}원 (사용률 0.0%)")
        return 0
    print(f"총 수입: {won(s.total_income)}원")
    print(f"총 지출: {won(s.total_expense)}원")
    print(f"잔액: {won(s.balance)}원")
    if s.budget is not None and s.usage_rate is not None:
        print(f"예산: {won(s.budget)}원 (사용률 {s.usage_rate:.1f}%)")
        if s.is_over_budget:
            print(f"[경고] 예산을 {won(s.total_expense - s.budget)}원 초과했습니다!")
    else:
        print("예산: 설정 안 됨 (budget set 으로 설정 가능)")
    print(f"지출 TOP {top}")
    if not s.top_categories:
        print("  (지출 없음)")
    for rank, item in enumerate(s.top_categories, start=1):
        print(f"{rank}) {item.category} {won(item.amount)}원")
    return 0


@log_execution
@measure_time
def cmd_budget_set(args: argparse.Namespace, svc: BudgetService) -> int:
    budget = svc.set_budget(parse_month(args.month), args.amount)
    print(f"[저장 완료] {budget.month} 예산 {won(budget.amount)}원")
    return 0


@log_execution
@measure_time
def cmd_budget_list(args: argparse.Namespace, svc: BudgetService) -> int:
    budgets = svc.list_budgets()
    if not budgets:
        print("[안내] 저장된 예산이 없습니다. budget set --month YYYY-MM --amount 금액 으로 설정하세요.")
        return 0
    print(format_table(("month", "amount"), [(b.month, won(b.amount)) for b in budgets]))
    return 0


@log_execution
@measure_time
def cmd_category_add(args: argparse.Namespace, svc: BudgetService) -> int:
    name = args.name if args.name is not None else input("카테고리명: ")
    added = svc.add_category(name)
    print(f"[저장 완료] category={added}")
    return 0


@log_execution
@measure_time
def cmd_category_list(args: argparse.Namespace, svc: BudgetService) -> int:
    for name in svc.list_categories():
        print(f"- {name}")
    return 0


@log_execution
@measure_time
def cmd_category_remove(args: argparse.Namespace, svc: BudgetService) -> int:
    moved = svc.remove_category(args.name, args.replace)
    if moved:
        print(f"[이동 완료] {moved}건을 '{args.name}' → '{args.replace}'(으)로 옮겼습니다.")
    print(f"[삭제 완료] category={args.name}")
    return 0


@log_execution
@measure_time
def cmd_update(args: argparse.Namespace, svc: BudgetService) -> int:
    before, after = svc.update_transaction(
        args.id, date=args.date, tx_type=args.type, category=args.category,
        amount=args.amount, memo=args.memo, tags=args.tags,
    )
    print(f"[수정 완료] id={after.id}")
    print(format_table(("구분", "date", "type", "category", "amount", "memo", "tags"), [
        ["수정 전", before.date, before.type, before.category, won(before.amount), before.memo, ",".join(before.tags)],
        ["수정 후", after.date, after.type, after.category, won(after.amount), after.memo, ",".join(after.tags)],
    ]))
    return 0


@log_execution
@measure_time
def cmd_delete(args: argparse.Namespace, svc: BudgetService) -> int:
    tx = svc.delete_transaction(args.id)
    print(f"[삭제 완료] id={tx.id} ({tx.date} {tx.category} {won(tx.amount)}원)")
    return 0


@log_execution
@measure_time
def cmd_import(args: argparse.Namespace, svc: BudgetService) -> int:
    result = svc.import_csv(Path(args.src))
    print(f"[완료] imported={result.imported}, skipped={result.skipped}")
    for err in result.errors:
        print(f"  - 건너뜀: {err}")
    return 0


@log_execution
@measure_time
def cmd_export(args: argparse.Namespace, svc: BudgetService) -> int:
    if not (args.month or args.date_from or args.date_to):
        raise ValidationError(
            "export 에는 기간 조건이 필요합니다.",
            "--month 2024-01 또는 --from 2024-01-01 --to 2024-01-31 중 하나 이상을 지정하세요.",
        )
    criteria = build_criteria(args)
    if args.month:
        month = parse_month(args.month)
        # --month 는 그 달 1일~31일 범위로 바꿔서 기간 조건에 합친다 (--from/--to와 함께 쓰면 교집합)
        criteria.date_from = max(filter(None, [criteria.date_from, f"{month}-01"]))
        criteria.date_to = min(filter(None, [criteria.date_to, f"{month}-31"]))
    out = Path(args.out)
    count = svc.export_csv(out, criteria)
    print(f"[완료] {out} ({count} records)")
    return 0


@log_execution
@measure_time
def cmd_backup(args: argparse.Namespace, svc: BudgetService) -> int:
    target = svc.backup()
    print(f"[백업 완료] {target}")
    return 0


@log_execution
@measure_time
def cmd_recurring_add(args: argparse.Namespace, svc: BudgetService) -> int:
    rule = RecurringRule(
        name=args.name.strip(), type=parse_type(args.type),  # type: ignore[arg-type]
        category=args.category.strip(), amount=parse_amount(args.amount),
        day=parse_positive_int(args.day, "--day"), memo=args.memo,
    )
    svc.add_recurring(rule)
    print(f"[저장 완료] 반복 규칙 '{rule.name}' (매월 {rule.day}일, {rule.category} {won(rule.amount)}원)")
    return 0


@log_execution
@measure_time
def cmd_recurring_list(args: argparse.Namespace, svc: BudgetService) -> int:
    rules = svc.list_recurring()
    if not rules:
        print("[안내] 등록된 반복 규칙이 없습니다.")
        return 0
    print(format_table(("name", "type", "category", "amount", "day", "memo"),
                       [(r.name, r.type, r.category, won(r.amount), str(r.day), r.memo) for r in rules]))
    return 0


@log_execution
@measure_time
def cmd_recurring_remove(args: argparse.Namespace, svc: BudgetService) -> int:
    svc.remove_recurring(args.name)
    print(f"[삭제 완료] 반복 규칙 '{args.name}'")
    return 0


@log_execution
@measure_time
def cmd_recurring_apply(args: argparse.Namespace, svc: BudgetService) -> int:
    created, skipped = svc.apply_recurring(parse_month(args.month))
    for tx in created:
        print(f"[생성] id={tx.id} {tx.date} {tx.category} {won(tx.amount)}원")
    if skipped:
        print(f"[건너뜀] 이미 생성됨: {', '.join(skipped)}")
    print(f"[완료] created={len(created)}, skipped={len(skipped)}")
    return 0


def cmd_help_of_group(args: argparse.Namespace, svc: BudgetService) -> int:
    """budget / category / recurring 를 하위 명령 없이 실행했을 때."""
    raise ValidationError(
        f"'{args.command}' 뒤에 하위 명령이 필요합니다.",
        f"{PROG} {args.command} --help 로 사용법을 확인하세요.",
    )


# ====================================================================== 실행 입구
def setup_logging(data_dir: Path) -> None:
    """실행 기록을 data/app.log 에 남긴다. (화면에는 출력하지 않음)"""
    logger = logging.getLogger("budget_app")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for h in list(logger.handlers):  # 테스트에서 여러 번 실행해도 기록이 중복되지 않게 정리
        logger.removeHandler(h)
        h.close()
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(data_dir / LOG_FILE, encoding="utf-8")
    except OSError as exc:
        raise DataFileError(
            f"저장 폴더를 사용할 수 없습니다: {data_dir} ({exc.strerror})",
            "--data-dir 로 쓰기 가능한 폴더를 지정하세요.",
        ) from exc
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)


@handle_errors
def main(argv: Sequence[str] | None = None) -> int:
    """프로그램 시작점. 종료 코드를 돌려준다 (0=정상, 1=오류, 2=사용법 오류)."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "handler", None):  # 명령 없이 실행하면 도움말 출력
        parser.print_help()
        return 0
    data_dir = Path(getattr(args, "data_dir", DEFAULT_DATA_DIR))
    setup_logging(data_dir)
    svc = BudgetService.from_data_dir(data_dir)
    print_notes(svc.initialize())  # 첫 실행이면 파일 3개 생성 + 안내
    return args.handler(args, svc)
