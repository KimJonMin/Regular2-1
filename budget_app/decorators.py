"""데코레이터(Decorator): 여러 명령에 공통으로 필요한 일을 '포장지'처럼 따로 분리한다.

비유: 모든 작업에 붙는 '안전관리 절차'입니다.
용접이든 배관이든 작업 전 TBM(작업 전 점검), 작업 후 작업일지 기록, 사고 시 보고 절차는 똑같죠.
이걸 작업마다 매번 적지 않고, '안전관리자'가 모든 작업을 감싸서 대신 처리합니다.

    @handle_errors      ← 사고(오류)가 나면 원인+힌트로 보고하고 종료 코드 1
    @log_execution      ← 작업일지(app.log)에 시작/끝 기록
    @measure_time       ← 걸린 시간 측정
    def cmd_add(...):   ← 실제 작업(거래 추가)만 집중

@이름 은 'cmd_add = handle_errors(log_execution(measure_time(cmd_add)))' 를 줄여 쓴 문법이다.
"""

from __future__ import annotations

import functools
import logging
import os
import sys
import time
from collections.abc import Callable
from typing import ParamSpec, TypeVar

from .errors import AppError

# ParamSpec/TypeVar: "감싼 뒤에도 원래 함수와 같은 인자·반환 타입을 가진다"는 타입 힌트용 도구
P = ParamSpec("P")
R = TypeVar("R")

# 이 프로그램 전용 로거. 실제 기록 위치(data/app.log)는 cli.setup_logging()에서 정한다.
logger = logging.getLogger("budget_app")


def handle_errors(func: Callable[P, int]) -> Callable[P, int]:
    """예외를 잡아 '[오류] 원인 / [힌트] 해결 방법'으로 출력하고, 0이 아닌 종료 코드를 돌려준다.

    스택트레이스(개발자용 오류 추적 정보)는 화면에 보이지 않고 app.log 에만 남는다.
    """

    @functools.wraps(func)  # 감싼 뒤에도 원래 함수 이름·설명이 유지되게 함
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except AppError as exc:  # 우리가 예상한 오류 (입력 오류, 없는 id 등)
            print(f"[오류] {exc.message}", file=sys.stderr)
            if exc.hint:
                print(f"[힌트] {exc.hint}", file=sys.stderr)
            logger.warning("AppError: %s", exc.message)
            return exc.exit_code
        except KeyboardInterrupt:  # Ctrl+C 로 중단
            print("\n[중단] 사용자가 입력을 취소했습니다. 저장된 내용은 없습니다.", file=sys.stderr)
            return 130
        except EOFError:  # 입력 도중 Ctrl+D/Ctrl+Z 또는 입력이 끊김
            print("\n[오류] 입력이 끝까지 들어오지 않았습니다.", file=sys.stderr)
            print("[힌트] 질문마다 값을 입력하고 Enter를 누르세요.", file=sys.stderr)
            return 1
        except Exception:  # 예상하지 못한 오류 → 화면엔 짧게, 자세한 내용은 로그로
            logger.exception("예상하지 못한 오류")
            print("[오류] 예상하지 못한 문제가 발생했습니다.", file=sys.stderr)
            print("[힌트] data/app.log 에 자세한 내용이 기록되었습니다. 입력값을 확인한 뒤 다시 실행하세요.",
                  file=sys.stderr)
            return 1

    return wrapper


def log_execution(func: Callable[P, R]) -> Callable[P, R]:
    """명령 실행의 시작과 끝(성공/실패)을 app.log 에 기록한다."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        logger.info("시작: %s", func.__name__)
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            logger.info("실패: %s (%s)", func.__name__, type(exc).__name__)
            raise  # 오류는 그대로 바깥(handle_errors)으로 넘긴다
        logger.info("완료: %s", func.__name__)
        return result

    return wrapper


def measure_time(func: Callable[P, R]) -> Callable[P, R]:
    """함수 실행에 걸린 시간을 재서 app.log 에 기록한다.
    환경 변수 BUDGET_APP_TIMING=1 이면 화면에도 표시한다.
    """

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()  # 아주 정밀한 스톱워치 시작
        try:
            return func(*args, **kwargs)
        finally:  # 성공하든 실패하든 시간은 기록
            elapsed = time.perf_counter() - start
            logger.info("소요 시간: %s %.4f초", func.__name__, elapsed)
            if _timing_enabled():
                print(f"[시간] {func.__name__}: {elapsed:.4f}초", file=sys.stderr)

    return wrapper


def _timing_enabled() -> bool:
    return os.environ.get("BUDGET_APP_TIMING") == "1"
