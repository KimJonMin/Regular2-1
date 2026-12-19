"""입력 검증 함수 모음.

비유: 자재 '입고 검사'입니다. 규격에 안 맞는 자재(잘못된 날짜, 음수 금액)는
창고에 들어가기 전에 돌려보내고, 무엇이 문제인지와 어떻게 고치면 되는지(힌트)를 알려 줍니다.

모든 함수는 '문자열을 받아 → 검사하고 → 올바른 값으로 돌려주거나 ValidationError를 낸다'.
"""

from __future__ import annotations

import re
from datetime import datetime

from .errors import ValidationError
from .models import ALLOWED_TYPES

# strptime은 "2024-1-5"처럼 자릿수가 모자라도 받아 주므로, 자릿수를 정규식으로 먼저 확인한다.
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


def parse_date(text: str) -> str:
    """'YYYY-MM-DD' 형식이면서 실제로 있는 날짜인지 검사한다. (2024-13-40 같은 날짜 거부)"""
    text = text.strip()
    try:
        if not DATE_RE.match(text):
            raise ValueError
        # strptime은 형식이 다르거나 없는 날짜(13월, 40일)면 ValueError를 낸다.
        return datetime.strptime(text, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValidationError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15") from None


def parse_month(text: str) -> str:
    """'YYYY-MM' 형식인지 검사한다."""
    text = text.strip()
    try:
        if not MONTH_RE.match(text):
            raise ValueError
        return datetime.strptime(text, "%Y-%m").strftime("%Y-%m")
    except ValueError:
        raise ValidationError("월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01") from None


def parse_amount(text: str | int) -> int:
    """양수 정수 금액인지 검사한다. '15,000'처럼 쉼표가 있어도 받아 준다."""
    cleaned = str(text).strip().replace(",", "")
    if not cleaned.isdigit():  # 음수 기호(-), 소수점, 글자가 섞이면 isdigit()이 False
        raise ValidationError("금액은 양수 정수로 입력하세요.", "예: 15000 (음수·소수·글자 불가)")
    amount = int(cleaned)
    if amount <= 0:
        raise ValidationError("금액은 0보다 커야 합니다.", "예: 15000")
    return amount


def parse_type(text: str) -> str:
    """income 또는 expense 인지 검사한다. (대소문자 무시)"""
    value = text.strip().lower()
    if value not in ALLOWED_TYPES:
        raise ValidationError(
            f"허용되지 않은 타입입니다: '{text}'.", "income(수입) 또는 expense(지출) 중 하나를 입력하세요."
        )
    return value


def parse_tags(text: str | None) -> list[str]:
    """'meal, lunch' → ['meal', 'lunch']. 빈 칸은 빼고 중복은 한 번만."""
    if not text:
        return []
    tags: list[str] = []
    for raw in text.split(","):
        tag = raw.strip()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def parse_category_name(text: str) -> str:
    """카테고리 이름 규칙: 비어 있지 않고, 쉼표·공백 없이 30자 이하."""
    name = text.strip()
    if not name:
        raise ValidationError("카테고리 이름이 비어 있습니다.", "예: food")
    if "," in name or " " in name or len(name) > 30:
        raise ValidationError("카테고리 이름에는 쉼표나 공백을 쓸 수 없습니다 (30자 이하).", "예: eating_out")
    return name


def parse_positive_int(text: str | int, label: str) -> int:
    """--limit, --top 처럼 1 이상의 정수가 필요한 옵션 검사."""
    try:
        value = int(text)
    except (TypeError, ValueError):
        raise ValidationError(f"{label}은(는) 정수여야 합니다.", f"예: {label} 5") from None
    if value < 1:
        raise ValidationError(f"{label}은(는) 1 이상이어야 합니다.", f"예: {label} 5")
    return value
