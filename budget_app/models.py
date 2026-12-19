"""데이터 모델(Model) 계층: '데이터가 어떻게 생겼는지'만 정의한다.

비유: 건축 도면의 '부재 일람표'입니다.
기둥(Transaction), 보(Budget)처럼 부재마다 어떤 치수(필드)를 갖는지 표로 정해 두면
창고(저장소)든 설계팀(서비스)이든 같은 표를 보고 일합니다.

- @dataclass: 필드만 적으면 __init__, __repr__, == 비교를 자동으로 만들어 주는 장식.
- 타입 힌트(str, int, list[str] ...): "이 칸에는 이 종류의 값이 들어간다"는 계약서.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

# 거래 타입으로 허용되는 값은 딱 두 가지. Literal로 적어 두면 편집기가 오타를 잡아 준다.
TransactionType = Literal["income", "expense"]
ALLOWED_TYPES: tuple[str, ...] = ("income", "expense")

# 카테고리 파일이 비어 있을 때 자동으로 만들어 줄 기본 카테고리 (미션의 '안 A')
DEFAULT_CATEGORIES: tuple[str, ...] = ("food", "transport", "rent", "salary", "etc")


@dataclass
class Transaction:
    """거래 내역 1건 (수입 또는 지출)."""

    id: str  # 예: "TX-000012" (유일한 번호)
    type: TransactionType  # "income"(수입) 또는 "expense"(지출)
    date: str  # "YYYY-MM-DD" 형식의 날짜 문자열
    amount: int  # 양수 정수 금액(원)
    category: str  # 등록된 카테고리 이름
    memo: str = ""  # 메모(선택)
    # 리스트 같은 '변하는 값'은 기본값을 바로 [] 로 쓰면 모든 객체가 같은 리스트를 공유하는
    # 사고가 나므로, default_factory=list 로 "객체마다 새 리스트"를 만들게 한다.
    tags: list[str] = field(default_factory=list)

    @property
    def month(self) -> str:
        """날짜에서 'YYYY-MM' 부분만 잘라 돌려준다. (월별 요약에 사용)"""
        return self.date[:7]

    @property
    def sort_key(self) -> tuple[str, str]:
        """최신순 정렬 기준: 날짜가 같으면 id(나중에 만든 것)가 더 최신."""
        return (self.date, self.id)

    def to_dict(self) -> dict[str, Any]:
        """파일에 저장하기 위해 딕셔너리로 바꾼다."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transaction":
        """파일에서 읽은 딕셔너리를 Transaction 객체로 되돌린다."""
        return cls(
            id=str(data["id"]),
            type=data["type"],
            date=str(data["date"]),
            amount=int(data["amount"]),
            category=str(data["category"]),
            memo=str(data.get("memo", "") or ""),
            tags=[str(t) for t in (data.get("tags") or [])],
        )


@dataclass
class Budget:
    """월 예산 1건."""

    month: str  # "YYYY-MM"
    amount: int  # 예산 금액(원)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Budget":
        return cls(month=str(data["month"]), amount=int(data["amount"]))


@dataclass
class RecurringRule:
    """(보너스) 월급·월세처럼 매달 반복되는 내역의 규칙."""

    name: str  # 규칙 이름 (예: "월세")
    type: TransactionType
    category: str
    amount: int
    day: int  # 매달 며칠에 생성할지 (1~28)
    memo: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecurringRule":
        return cls(
            name=str(data["name"]),
            type=data["type"],
            category=str(data["category"]),
            amount=int(data["amount"]),
            day=int(data["day"]),
            memo=str(data.get("memo", "") or ""),
        )


@dataclass
class SearchCriteria:
    """검색 조건 묶음. 비어 있는 조건(None)은 '따지지 않음'을 뜻한다."""

    date_from: str | None = None  # 시작 날짜(포함)
    date_to: str | None = None  # 끝 날짜(포함)
    category: str | None = None
    type: str | None = None
    keyword: str | None = None  # 메모에 들어 있는 글자
    tag: str | None = None

    def matches(self, tx: Transaction) -> bool:
        """거래 1건이 모든 조건을 만족하면 True. (조건은 AND로 묶인다)"""
        # 날짜 문자열은 "YYYY-MM-DD"로 자릿수가 고정이라 문자열 비교만으로 크기 비교가 된다.
        if self.date_from and tx.date < self.date_from:
            return False
        if self.date_to and tx.date > self.date_to:
            return False
        if self.category and tx.category != self.category:
            return False
        if self.type and tx.type != self.type:
            return False
        if self.keyword and self.keyword.lower() not in tx.memo.lower():
            return False
        if self.tag and self.tag not in tx.tags:
            return False
        return True


@dataclass
class CategorySpending:
    """카테고리별 지출 합계 (summary의 TOP N 한 줄)."""

    category: str
    amount: int


@dataclass
class MonthlySummary:
    """월별 요약 결과. 계산은 서비스가 하고, 화면 출력은 CLI가 한다."""

    month: str
    total_income: int
    total_expense: int
    count: int  # 그 달의 거래 건수 (0이면 '데이터 없음')
    top_categories: list[CategorySpending]
    budget: int | None = None  # 예산이 없으면 None

    @property
    def balance(self) -> int:
        """잔액 = 총수입 - 총지출"""
        return self.total_income - self.total_expense

    @property
    def usage_rate(self) -> float | None:
        """예산 사용률(%). 예산이 없으면 None."""
        if not self.budget:
            return None
        return self.total_expense / self.budget * 100

    @property
    def is_over_budget(self) -> bool:
        return self.budget is not None and self.total_expense > self.budget
