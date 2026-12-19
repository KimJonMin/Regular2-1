"""저장소(Repository) 계층: 파일 읽기/쓰기만 책임진다.

비유: '자재 창고 관리자'입니다.
설계팀(서비스)은 "기둥 10개 주세요"라고만 말하고, 창고가 어느 선반에 있는지,
어떤 순서로 꺼내는지는 창고 관리자만 압니다. 저장 형식을 JSONL에서 CSV로 바꾸더라도
이 파일만 고치면 되고 서비스·CLI는 그대로입니다.

저장 형식: JSONL (JSON Lines) = 한 줄에 JSON 1개 = 거래 1건
    {"id": "TX-000001", "type": "expense", "date": "2024-01-15", ...}
    {"id": "TX-000002", "type": "income", ...}

핵심 기법 두 가지
1) 제너레이터(yield) 스트리밍 읽기
   파일을 통째로 메모리에 올리지 않고 '한 줄 읽고 → 넘겨주고 → 다음 줄'을 반복한다.
   컨베이어 벨트처럼 자재를 하나씩 흘려보내는 방식이라 파일이 100만 줄이어도 메모리는 거의 그대로다.
2) 원자적 교체(atomic replace) 쓰기
   수정/삭제 시 원본을 바로 덮어쓰지 않고, 임시 파일에 다 쓴 뒤 os.replace()로 한 번에 바꿔 끼운다.
   배관 교체할 때 바이패스 라인을 먼저 깔고 밸브를 한 번에 전환하는 것과 같다.
   중간에 전원이 나가도 '옛 파일' 아니면 '새 파일' 둘 중 하나만 남아 데이터가 반쪽 나지 않는다.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from .errors import DataFileError, NotFoundError
from .models import DEFAULT_CATEGORIES, Budget, RecurringRule, Transaction

# 저장 파일 이름 (3개 필수 + 보너스 1개)
TRANSACTIONS_FILE = "transactions.jsonl"
CATEGORIES_FILE = "categories.jsonl"
BUDGETS_FILE = "budgets.jsonl"
RECURRING_FILE = "recurring.jsonl"
BACKUP_DIR = "backups"

# 거래 id 모양: "TX-" + 6자리 숫자
ID_PREFIX = "TX-"
ID_PATTERN = re.compile(r"^TX-(\d+)$")


class JsonlFile:
    """JSONL 파일 하나를 다루는 공통 도구. 아래 저장소 클래스들이 모두 이것을 쓴다."""

    def __init__(self, path: Path) -> None:
        self.path: Path = path

    def ensure_exists(self) -> bool:
        """파일이 없으면 빈 파일을 만든다. 새로 만들었으면 True."""
        if self.path.exists():
            return False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.touch()
        except OSError as exc:
            raise DataFileError(
                f"저장 파일을 만들 수 없습니다: {self.path} ({exc.strerror})",
                "폴더 쓰기 권한을 확인하거나 --data-dir 로 다른 폴더를 지정하세요.",
            ) from exc
        return True

    def iter_records(self) -> Iterator[dict[str, Any]]:
        """[제너레이터] 파일을 한 줄씩 읽어 딕셔너리를 하나씩 yield 한다.

        - for 문이 '다음 거 주세요' 할 때마다 한 줄만 읽어서 넘겨준다.
        - 그래서 파일 전체가 메모리에 올라가지 않는다(스트리밍).
        - 깨진 줄이 있으면 프로그램을 멈추지 않고 경고만 남기고 건너뛴다.
        """
        if not self.path.exists():
            return  # 파일이 없으면 아무것도 내보내지 않고 끝 (빈 제너레이터)
        try:
            with self.path.open("r", encoding="utf-8") as f:
                for line_no, line in enumerate(f, start=1):  # 파일 객체 자체가 '한 줄씩' 읽는 반복자
                    line = line.strip()
                    if not line:
                        continue  # 빈 줄은 무시
                    try:
                        yield json.loads(line)  # ← 여기서 한 건을 넘겨주고 잠시 멈춘다
                    except json.JSONDecodeError:
                        print(
                            f"[경고] {self.path.name} {line_no}번째 줄이 깨져 있어 건너뜁니다.",
                            file=sys.stderr,
                        )
        except OSError as exc:
            raise DataFileError(
                f"저장 파일을 읽을 수 없습니다: {self.path} ({exc.strerror})",
                "파일이 다른 프로그램에서 열려 있지 않은지, 읽기 권한이 있는지 확인하세요.",
            ) from exc

    def append(self, record: dict[str, Any]) -> None:
        """맨 끝에 한 줄 추가. (기존 내용을 건드리지 않으므로 add에는 이 방식이 안전하고 빠르다)"""
        self.append_many([record])

    def append_many(self, records: Iterable[dict[str, Any]]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                for record in records:
                    # ensure_ascii=False: 한글을 \uXXXX 로 바꾸지 않고 그대로 저장
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as exc:
            raise DataFileError(
                f"저장 파일에 쓸 수 없습니다: {self.path} ({exc.strerror})",
                "디스크 용량과 쓰기 권한을 확인하세요.",
            ) from exc

    def rewrite(self, records: Iterable[dict[str, Any]]) -> None:
        """[원자적 교체] 임시 파일에 전부 쓴 뒤 os.replace()로 원본과 바꿔 끼운다.

        records 자리에 제너레이터를 넘기면 '읽으면서 바로 임시 파일에 쓰기'가 되어
        수정/삭제할 때도 파일 전체를 메모리에 올리지 않는다.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # 같은 폴더에 임시 파일을 만들어야 os.replace가 '한 번에 바꿔 끼우기'로 동작한다.
        fd, tmp_name = tempfile.mkstemp(prefix=self.path.stem + "_", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp:
                for record in records:
                    tmp.write(json.dumps(record, ensure_ascii=False) + "\n")
                tmp.flush()
                os.fsync(tmp.fileno())  # 디스크에 실제로 기록될 때까지 기다림
            os.replace(tmp_name, self.path)  # ← 원자적 교체 (옛 파일 ↔ 새 파일)
        except BaseException as exc:
            # 실패하면 임시 파일만 지우고 원본은 그대로 둔다.
            if os.path.exists(tmp_name):
                os.remove(tmp_name)
            if isinstance(exc, OSError):
                raise DataFileError(
                    f"저장 파일을 갱신할 수 없습니다: {self.path} ({exc.strerror})",
                    "파일이 다른 프로그램(엑셀 등)에서 열려 있으면 닫고 다시 실행하세요.",
                ) from exc
            raise


class TransactionRepository:
    """거래 내역 저장소 (transactions.jsonl)."""

    def __init__(self, data_dir: Path) -> None:
        self.file = JsonlFile(data_dir / TRANSACTIONS_FILE)

    def ensure_file(self) -> bool:
        return self.file.ensure_exists()

    def iter_all(self) -> Iterator[Transaction]:
        """[제너레이터] 저장된 거래를 파일 순서대로 한 건씩 yield."""
        for record in self.file.iter_records():
            try:
                yield Transaction.from_dict(record)
            except (KeyError, ValueError, TypeError):
                print(f"[경고] 필드가 빠진 거래 데이터를 건너뜁니다: {record}", file=sys.stderr)

    def next_id(self) -> str:
        """지금까지의 가장 큰 번호 + 1 로 새 id를 만든다. (스트리밍으로 한 번 훑음)"""
        max_no = 0
        for tx in self.iter_all():
            m = ID_PATTERN.match(tx.id)
            if m:
                max_no = max(max_no, int(m.group(1)))
        return f"{ID_PREFIX}{max_no + 1:06d}"

    def add(self, tx: Transaction) -> None:
        self.file.append(tx.to_dict())

    def add_many(self, txs: Iterable[Transaction]) -> None:
        self.file.append_many(tx.to_dict() for tx in txs)

    def get(self, tx_id: str) -> Transaction:
        """id로 1건 찾기. 없으면 NotFoundError."""
        for tx in self.iter_all():
            if tx.id == tx_id:
                return tx  # 찾는 순간 멈춘다 (나머지 줄은 읽지 않음)
        raise NotFoundError(
            f"id={tx_id} 거래가 없습니다.",
            "python -m budget_app list 로 id를 먼저 확인하세요.",
        )

    def exists(self, tx_id: str) -> bool:
        return any(tx.id == tx_id for tx in self.iter_all())

    def update(self, updated: Transaction) -> None:
        """같은 id의 줄만 새 값으로 바꿔서 원자적으로 다시 쓴다."""
        self.get(updated.id)  # 없으면 여기서 NotFoundError

        def replaced() -> Iterator[dict[str, Any]]:
            # 읽으면서 바로 내보내는 제너레이터 → 임시 파일로 흘러간다
            for tx in self.iter_all():
                yield (updated if tx.id == updated.id else tx).to_dict()

        self.file.rewrite(replaced())

    def delete(self, tx_id: str) -> Transaction:
        """해당 id 줄만 빼고 원자적으로 다시 쓴다. 지운 거래를 돌려준다."""
        target = self.get(tx_id)  # 없으면 여기서 NotFoundError
        self.file.rewrite(tx.to_dict() for tx in self.iter_all() if tx.id != tx_id)
        return target

    def rewrite_with(self, change: Callable[[Transaction], Transaction]) -> int:
        """모든 거래에 change 함수를 적용해 다시 쓴다. 바뀐 건수를 돌려준다.
        (카테고리 삭제 시 '대체 카테고리로 일괄 변경'에 사용)
        """
        changed = 0

        def mapped() -> Iterator[dict[str, Any]]:
            nonlocal changed
            for tx in self.iter_all():
                new_tx = change(tx)
                if new_tx != tx:
                    changed += 1
                yield new_tx.to_dict()

        self.file.rewrite(mapped())
        return changed


class CategoryStore:
    """카테고리 저장소 (categories.jsonl). 한 줄 = {"name": "food"}"""

    def __init__(self, data_dir: Path) -> None:
        self.file = JsonlFile(data_dir / CATEGORIES_FILE)

    def ensure_defaults(self) -> list[str]:
        """카테고리 파일이 없거나 비어 있으면 기본 카테고리를 만든다(안 A). 만든 목록을 돌려준다."""
        self.file.ensure_exists()
        if any(True for _ in self.file.iter_records()):  # 한 줄이라도 있으면 그대로 둔다
            return []
        self.file.append_many({"name": name} for name in DEFAULT_CATEGORIES)
        return list(DEFAULT_CATEGORIES)

    def list(self) -> list[str]:
        # 카테고리는 많아야 수십 개라 리스트로 받아도 충분하다.
        return [str(r["name"]) for r in self.file.iter_records() if r.get("name")]

    def exists(self, name: str) -> bool:
        return name in self.list()

    def add(self, name: str) -> None:
        self.file.append({"name": name})

    def remove(self, name: str) -> None:
        self.file.rewrite({"name": n} for n in self.list() if n != name)


class BudgetStore:
    """월 예산 저장소 (budgets.jsonl). 한 줄 = {"month": "2024-01", "amount": 500000}"""

    def __init__(self, data_dir: Path) -> None:
        self.file = JsonlFile(data_dir / BUDGETS_FILE)

    def ensure_file(self) -> bool:
        return self.file.ensure_exists()

    def list(self) -> list[Budget]:
        return [Budget.from_dict(r) for r in self.file.iter_records()]

    def get(self, month: str) -> Budget | None:
        for record in self.file.iter_records():
            if record.get("month") == month:
                return Budget.from_dict(record)
        return None

    def set(self, budget: Budget) -> None:
        """같은 달이 있으면 바꾸고, 없으면 추가한다(upsert). 달 순서로 정렬해 저장."""
        others = [b for b in self.list() if b.month != budget.month]
        merged = sorted(others + [budget], key=lambda b: b.month)
        self.file.rewrite(b.to_dict() for b in merged)


class RecurringStore:
    """(보너스) 반복 내역 규칙 저장소 (recurring.jsonl)."""

    def __init__(self, data_dir: Path) -> None:
        self.file = JsonlFile(data_dir / RECURRING_FILE)

    def list(self) -> list[RecurringRule]:
        return [RecurringRule.from_dict(r) for r in self.file.iter_records()]

    def add(self, rule: RecurringRule) -> None:
        self.file.append(rule.to_dict())

    def remove(self, name: str) -> None:
        self.file.rewrite(r.to_dict() for r in self.list() if r.name != name)


def backup_data_dir(data_dir: Path) -> Path:
    """(보너스) data 폴더의 .jsonl 파일들을 backups/backup_YYYYMMDD_HHMMSS/ 로 복사한다."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = data_dir / BACKUP_DIR / f"backup_{stamp}"
    try:
        target.mkdir(parents=True, exist_ok=False)
        for src in sorted(data_dir.glob("*.jsonl")):
            shutil.copy2(src, target / src.name)  # copy2: 수정 시각 같은 정보까지 복사
    except FileExistsError as exc:
        raise DataFileError("같은 시각의 백업이 이미 있습니다.", "1초 뒤에 다시 실행하세요.") from exc
    except OSError as exc:
        raise DataFileError(
            f"백업을 만들 수 없습니다: {target} ({exc.strerror})",
            "디스크 용량과 쓰기 권한을 확인하세요.",
        ) from exc
    return target
