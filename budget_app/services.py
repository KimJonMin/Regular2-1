"""서비스(Service) 계층: 가계부의 '업무 규칙'을 담당한다.

비유: '설계 검토팀'입니다.
안내 데스크(CLI)가 받아 온 요청을 규칙에 맞는지 검토하고(카테고리 등록 여부, 예산 계산 등),
창고 관리자(저장소)에게 자재를 꺼내거나 넣으라고 지시합니다.
화면에 어떻게 보여 줄지는 신경 쓰지 않고, 계산 결과(데이터)만 돌려줍니다.
"""

from __future__ import annotations

import csv
import heapq
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from .errors import ConflictError, DataFileError, NotFoundError, ValidationError
from .models import (
    Budget,
    CategorySpending,
    MonthlySummary,
    RecurringRule,
    SearchCriteria,
    Transaction,
)
from .repository import (
    BudgetStore,
    CategoryStore,
    RecurringStore,
    TransactionRepository,
    backup_data_dir,
)
from .validators import parse_amount, parse_category_name, parse_date, parse_tags, parse_type

# import/export CSV 고정 스키마 (미션에서 정한 최소 스키마)
CSV_COLUMNS: tuple[str, ...] = ("date", "type", "category", "amount", "memo", "tags")
CSV_REQUIRED: tuple[str, ...] = ("date", "type", "category", "amount")


@dataclass
class ImportResult:
    """import 결과: 등록 건수, 건너뛴 건수, 건너뛴 이유 목록."""

    imported: int
    skipped: int
    errors: list[str]


def latest_first(txs: Iterator[Transaction], limit: int | None = None) -> list[Transaction]:
    """[스트리밍 + 최신순] 제너레이터에서 흘러오는 거래 중 최신 N건만 고른다.

    heapq.nlargest(N, ...)는 '가장 큰 N개만 들고 있는 작은 바구니'처럼 동작한다.
    파일이 100만 줄이어도 메모리에는 N건만 남는다. (limit이 없으면 조건에 맞는 건만 정렬)
    """
    if limit is None:
        return sorted(txs, key=lambda t: t.sort_key, reverse=True)
    return heapq.nlargest(limit, txs, key=lambda t: t.sort_key)


class BudgetService:
    """가계부 업무 규칙을 모아 둔 클래스. 저장소 3~4개를 받아서 조합해 쓴다."""

    def __init__(
        self,
        transactions: TransactionRepository,
        categories: CategoryStore,
        budgets: BudgetStore,
        recurring: RecurringStore,
        data_dir: Path,
    ) -> None:
        self.transactions = transactions
        self.categories = categories
        self.budgets = budgets
        self.recurring = recurring
        self.data_dir = data_dir

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> "BudgetService":
        """data 폴더 경로 하나로 저장소들을 모두 준비한다."""
        return cls(
            TransactionRepository(data_dir),
            CategoryStore(data_dir),
            BudgetStore(data_dir),
            RecurringStore(data_dir),
            data_dir,
        )

    # ------------------------------------------------------------------ 초기화
    def initialize(self) -> list[str]:
        """첫 실행 준비: 저장 파일 3개가 없으면 만들고, 카테고리가 비면 기본값 생성.
        새로 만든 것들의 안내 문구 목록을 돌려준다.
        """
        notes: list[str] = []
        if self.transactions.ensure_file():
            notes.append(f"거래 파일을 새로 만들었습니다: {self.transactions.file.path}")
        if self.budgets.ensure_file():
            notes.append(f"예산 파일을 새로 만들었습니다: {self.budgets.file.path}")
        created = self.categories.ensure_defaults()
        if created:
            notes.append(f"기본 카테고리를 만들었습니다: {', '.join(created)}")
        return notes

    # ------------------------------------------------------------------ 카테고리
    def require_category(self, name: str) -> str:
        """등록된 카테고리인지 확인. 아니면 등록 방법을 힌트로 알려 준다."""
        if not self.categories.exists(name):
            registered = ", ".join(self.categories.list()) or "(없음)"
            raise ValidationError(
                f"등록되지 않은 카테고리입니다: '{name}'. (등록된 카테고리: {registered})",
                f"python -m budget_app category add --name {name} 로 먼저 등록하세요.",
            )
        return name

    def list_categories(self) -> list[str]:
        return self.categories.list()

    def add_category(self, name: str) -> str:
        name = parse_category_name(name)
        if self.categories.exists(name):
            raise ConflictError(f"이미 등록된 카테고리입니다: {name}", "category list 로 목록을 확인하세요.")
        self.categories.add(name)
        return name

    def category_usage(self, name: str) -> int:
        """이 카테고리를 쓰는 거래 건수 (스트리밍으로 셈)."""
        return sum(1 for tx in self.transactions.iter_all() if tx.category == name)

    def remove_category(self, name: str, replace_with: str | None = None) -> int:
        """카테고리 삭제. 사용 중이면 막고, --replace 로 대체 카테고리를 주면 옮긴 뒤 삭제.
        옮긴 거래 건수를 돌려준다.
        """
        if not self.categories.exists(name):
            raise NotFoundError(f"없는 카테고리입니다: {name}", "category list 로 목록을 확인하세요.")
        used = self.category_usage(name)
        moved = 0
        if used:
            if not replace_with:
                raise ConflictError(
                    f"'{name}' 카테고리를 쓰는 거래가 {used}건 있어 삭제할 수 없습니다.",
                    f"대체 카테고리를 지정하세요. 예: category remove --name {name} --replace etc",
                )
            if replace_with == name:
                raise ValidationError("대체 카테고리가 삭제할 카테고리와 같습니다.", "다른 카테고리를 지정하세요.")
            self.require_category(replace_with)
            moved = self.transactions.rewrite_with(
                lambda tx: replace(tx, category=replace_with) if tx.category == name else tx
            )
        self.categories.remove(name)
        return moved

    # ------------------------------------------------------------------ 거래 CRUD
    def add_transaction(
        self,
        date: str,
        tx_type: str,
        category: str,
        amount: int | str,
        memo: str = "",
        tags: list[str] | None = None,
    ) -> Transaction:
        """검증 → id 발급 → 저장. 만든 거래를 돌려준다."""
        tx = Transaction(
            id=self.transactions.next_id(),
            type=parse_type(tx_type),  # type: ignore[arg-type]
            date=parse_date(date),
            amount=parse_amount(amount),
            category=self.require_category(category),
            memo=memo.strip(),
            tags=tags or [],
        )
        self.transactions.add(tx)
        return tx

    def get_transaction(self, tx_id: str) -> Transaction:
        return self.transactions.get(tx_id)

    def update_transaction(
        self,
        tx_id: str,
        *,
        date: str | None = None,
        tx_type: str | None = None,
        category: str | None = None,
        amount: str | int | None = None,
        memo: str | None = None,
        tags: str | None = None,
    ) -> tuple[Transaction, Transaction]:
        """옵션으로 받은 필드만 바꾼다. (수정 전, 수정 후)를 돌려준다."""
        before = self.transactions.get(tx_id)  # 없는 id면 NotFoundError
        changes: dict[str, object] = {}
        if date is not None:
            changes["date"] = parse_date(date)
        if tx_type is not None:
            changes["type"] = parse_type(tx_type)
        if category is not None:
            changes["category"] = self.require_category(category)
        if amount is not None:
            changes["amount"] = parse_amount(amount)
        if memo is not None:
            changes["memo"] = memo.strip()
        if tags is not None:
            changes["tags"] = parse_tags(tags)
        if not changes:
            raise ValidationError(
                "바꿀 항목이 없습니다.",
                "예: update --id TX-000001 --amount 20000 --memo 저녁",
            )
        after = replace(before, **changes)  # dataclass의 일부 필드만 바꾼 '새 객체'
        self.transactions.update(after)
        return before, after

    def delete_transaction(self, tx_id: str) -> Transaction:
        return self.transactions.delete(tx_id)

    # ------------------------------------------------------------------ 조회·검색
    def list_transactions(self, limit: int) -> list[Transaction]:
        return latest_first(self.transactions.iter_all(), limit)

    def iter_matching(self, criteria: SearchCriteria) -> Iterator[Transaction]:
        """[제너레이터] 조건에 맞는 거래만 흘려보낸다. (제너레이터 표현식 = 필터가 달린 컨베이어)"""
        return (tx for tx in self.transactions.iter_all() if criteria.matches(tx))

    def search(self, criteria: SearchCriteria, limit: int | None = None) -> list[Transaction]:
        if criteria.date_from and criteria.date_to and criteria.date_from > criteria.date_to:
            raise ValidationError("--from 날짜가 --to 날짜보다 늦습니다.", "예: --from 2024-01-01 --to 2024-01-31")
        return latest_first(self.iter_matching(criteria), limit)

    # ------------------------------------------------------------------ 요약·예산
    def summarize_month(self, month: str, top: int) -> MonthlySummary:
        """해당 월의 총수입·총지출·카테고리별 지출 TOP N·예산 정보를 계산한다.
        거래를 한 건씩 흘려보내며 누적 합계만 들고 있으므로 메모리를 거의 쓰지 않는다.
        """
        income = expense = count = 0
        by_category: dict[str, int] = defaultdict(int)  # 처음 보는 키는 0에서 시작하는 딕셔너리
        for tx in self.transactions.iter_all():
            if tx.month != month:
                continue
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                by_category[tx.category] += tx.amount
        top_items = heapq.nlargest(top, by_category.items(), key=lambda kv: kv[1])
        budget = self.budgets.get(month)
        return MonthlySummary(
            month=month,
            total_income=income,
            total_expense=expense,
            count=count,
            top_categories=[CategorySpending(c, a) for c, a in top_items],
            budget=budget.amount if budget else None,
        )

    def set_budget(self, month: str, amount: int | str) -> Budget:
        budget = Budget(month=month, amount=parse_amount(amount))
        self.budgets.set(budget)
        return budget

    def list_budgets(self) -> list[Budget]:
        return self.budgets.list()

    # ------------------------------------------------------------------ CSV 입출력
    def import_csv(self, path: Path) -> ImportResult:
        """CSV를 한 줄씩 읽어 검증 후 등록. 잘못된 줄은 건너뛰고 이유를 모은다.
        모든 줄을 검사한 뒤 한 번에 추가하므로, 중간에 오류가 나도 반쪽만 들어가지 않는다.
        """
        if not path.exists():
            raise DataFileError(f"가져올 파일이 없습니다: {path}", "파일 경로와 이름을 확인하세요.")
        errors: list[str] = []
        new_txs: list[Transaction] = []
        next_no = int(self.transactions.next_id()[3:])  # "TX-000013" → 13
        known = set(self.categories.list())
        try:
            # utf-8-sig: 엑셀이 붙이는 BOM(파일 맨 앞 보이지 않는 표시)도 자동으로 처리
            with path.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)  # 첫 줄(헤더)을 키로 쓰는 딕셔너리로 한 줄씩 읽음
                missing = [c for c in CSV_REQUIRED if c not in (reader.fieldnames or [])]
                if missing:
                    raise ValidationError(
                        f"CSV 헤더에 필수 열이 없습니다: {', '.join(missing)}",
                        "첫 줄을 date,type,category,amount,memo,tags 로 맞추세요.",
                    )
                for line_no, row in enumerate(reader, start=2):  # 1번 줄은 헤더
                    try:
                        category = (row.get("category") or "").strip()
                        if category not in known:
                            raise ValidationError(f"등록되지 않은 카테고리 '{category}'")
                        tx = Transaction(
                            id=f"TX-{next_no:06d}",
                            type=parse_type(row.get("type") or ""),  # type: ignore[arg-type]
                            date=parse_date(row.get("date") or ""),
                            amount=parse_amount(row.get("amount") or ""),
                            category=category,
                            memo=(row.get("memo") or "").strip(),
                            tags=parse_tags(row.get("tags")),
                        )
                    except ValidationError as exc:
                        errors.append(f"{line_no}번째 줄: {exc.message}")
                        continue
                    new_txs.append(tx)
                    next_no += 1
        except UnicodeDecodeError as exc:
            raise DataFileError("CSV 파일이 UTF-8 형식이 아닙니다.", "엑셀에서 'CSV UTF-8'로 다시 저장하세요.") from exc
        except OSError as exc:
            raise DataFileError(f"CSV 파일을 읽을 수 없습니다: {path} ({exc.strerror})",
                                "파일이 다른 프로그램에서 열려 있지 않은지 확인하세요.") from exc
        self.transactions.add_many(new_txs)
        return ImportResult(imported=len(new_txs), skipped=len(errors), errors=errors)

    def export_csv(self, path: Path, criteria: SearchCriteria) -> int:
        """조건에 맞는 거래를 날짜 오름차순으로 CSV에 쓴다. 쓴 건수를 돌려준다."""
        txs = sorted(self.iter_matching(criteria), key=lambda t: t.sort_key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            # utf-8-sig: 한글 윈도우 엑셀에서 더블클릭해도 글자가 깨지지 않게 BOM을 붙인 UTF-8
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                for tx in txs:
                    writer.writerow({
                        "date": tx.date, "type": tx.type, "category": tx.category,
                        "amount": tx.amount, "memo": tx.memo, "tags": ",".join(tx.tags),
                    })
        except OSError as exc:
            raise DataFileError(f"CSV 파일을 쓸 수 없습니다: {path} ({exc.strerror})",
                                "엑셀에서 같은 파일을 열어 두었다면 닫고 다시 실행하세요.") from exc
        return len(txs)

    # ------------------------------------------------------------------ 보너스
    def backup(self) -> Path:
        return backup_data_dir(self.data_dir)

    def add_recurring(self, rule: RecurringRule) -> RecurringRule:
        if any(r.name == rule.name for r in self.recurring.list()):
            raise ConflictError(f"같은 이름의 반복 규칙이 있습니다: {rule.name}", "다른 이름을 쓰세요.")
        self.require_category(rule.category)
        if not 1 <= rule.day <= 28:
            raise ValidationError("반복 날짜는 1~28일만 가능합니다.", "모든 달에 있는 날짜만 허용합니다. 예: --day 25")
        self.recurring.add(rule)
        return rule

    def list_recurring(self) -> list[RecurringRule]:
        return self.recurring.list()

    def remove_recurring(self, name: str) -> None:
        if not any(r.name == name for r in self.recurring.list()):
            raise NotFoundError(f"없는 반복 규칙입니다: {name}", "recurring list 로 이름을 확인하세요.")
        self.recurring.remove(name)

    def apply_recurring(self, month: str) -> tuple[list[Transaction], list[str]]:
        """반복 규칙으로 해당 월 거래를 만든다. 이미 만든 규칙은 건너뛴다(중복 방지 태그 사용)."""
        created: list[Transaction] = []
        skipped: list[str] = []
        for rule in self.recurring.list():
            marker = f"recurring:{rule.name}"
            already = any(tx.month == month and marker in tx.tags for tx in self.transactions.iter_all())
            if already:
                skipped.append(rule.name)
                continue
            tx = self.add_transaction(
                date=f"{month}-{rule.day:02d}", tx_type=rule.type, category=rule.category,
                amount=rule.amount, memo=rule.memo or rule.name, tags=[marker],
            )
            created.append(tx)
        return created, skipped
