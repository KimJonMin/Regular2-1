"""(보너스) 콘솔 표 정렬 출력. 외부 라이브러리 없이 문자열만으로 줄을 맞춘다.

비유: 도면의 '표제란' 칸 맞추기입니다.
한글은 화면에서 영문보다 2배 넓게 보이기 때문에 글자 수(len)가 아니라
'화면 폭'을 계산해서 공백을 채워야 세로줄이 반듯하게 맞습니다.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from .models import Transaction

TX_HEADERS: tuple[str, ...] = ("id", "date", "type", "category", "amount", "memo", "tags")
# 오른쪽 정렬할 열 (금액은 오른쪽 정렬이 읽기 편하다)
RIGHT_ALIGNED: set[str] = {"amount"}


def display_width(text: str) -> int:
    """화면에서 차지하는 폭. 한글·한자 같은 전각 문자는 2칸으로 센다."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def pad(text: str, width: int, right: bool = False) -> str:
    """화면 폭 기준으로 공백을 채운다."""
    gap = width - display_width(text)
    return (" " * gap + text) if right else (text + " " * gap)


def won(amount: int) -> str:
    """15000 → '15,000'"""
    return f"{amount:,}"


def format_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """머리글과 행들을 받아 '|'로 구분된 정렬된 표 문자열을 만든다."""
    widths = [display_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], display_width(cell))

    def line(cells: Sequence[str]) -> str:
        return " | ".join(pad(c, widths[i], headers[i] in RIGHT_ALIGNED) for i, c in enumerate(cells)).rstrip()

    sep = "-+-".join("-" * w for w in widths)
    return "\n".join([line(headers), sep] + [line(r) for r in rows])


def transaction_row(tx: Transaction) -> list[str]:
    return [tx.id, tx.date, tx.type, tx.category, won(tx.amount), tx.memo, ",".join(tx.tags)]


def format_transactions(txs: Sequence[Transaction]) -> str:
    return format_table(TX_HEADERS, [transaction_row(tx) for tx in txs])
