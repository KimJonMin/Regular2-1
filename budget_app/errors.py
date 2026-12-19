"""프로그램 전체에서 쓰는 '예상된 오류' 클래스 모음.

비유: 현장에서 쓰는 '부적합 보고서(NCR) 양식'입니다.
어디서 문제가 생기든 같은 양식(원인 + 해결 힌트)으로 보고하면,
맨 바깥의 데코레이터(decorators.handle_errors)가 이 양식을 읽어서
사용자에게 "[오류] ... / [힌트] ..." 형태로 깔끔하게 보여 줍니다.
그래서 스택트레이스(빨간 오류 덩어리)가 화면에 나오지 않습니다.
"""

from __future__ import annotations


class AppError(Exception):
    """모든 예상된 오류의 부모 클래스. message(원인)와 hint(해결 방법)를 함께 가진다."""

    # 오류 종료 코드(0이 아닌 값). 자식 클래스에서 필요하면 바꿀 수 있다.
    exit_code: int = 1

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message: str = message  # 무엇이 잘못됐는지 (원인)
        self.hint: str = hint  # 어떻게 고치면 되는지 (해결 힌트)


class ValidationError(AppError):
    """입력값이 규칙에 맞지 않을 때 (날짜 형식, 음수 금액, 잘못된 type 등)."""


class NotFoundError(AppError):
    """찾는 데이터가 없을 때 (없는 id, 없는 카테고리 등)."""


class ConflictError(AppError):
    """규칙상 할 수 없는 작업일 때 (사용 중인 카테고리 삭제, 중복 등록 등)."""


class DataFileError(AppError):
    """저장 파일을 읽거나 쓰는 데 문제가 있을 때 (권한, 경로, 깨진 파일 등)."""
