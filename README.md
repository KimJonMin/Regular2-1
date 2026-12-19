# 나만의 용돈 기입장 (budget_app)

파일에 저장되는 파이썬 콘솔 가계부입니다. 수입·지출을 기록하고 검색·월별 요약·예산 경고·CSV 입출력까지 터미널 명령 하나로 처리합니다. 외부 라이브러리 없이 **파이썬 표준 라이브러리만** 사용했습니다.

| 항목 | 내용 |
|---|---|
| 실행 | `python -m budget_app <command> [options]` |
| 저장 | `./data` 폴더의 JSONL 파일 3개 (`transactions` · `categories` · `budgets`) |
| 핵심 설계 | 모델 / 저장소 / 서비스 / CLI 4계층, 제너레이터 스트리밍, 데코레이터, 타입 힌트 |
| 테스트 | `unittest` 18개 통과 (Python 3.10 · 3.13) |
| 저장소 URL | (GitHub 업로드 후 기입) |

## 1. 한눈에 보는 원리

### 1-1. 4계층 구조

명령 하나는 위에서 아래로 내려갔다가 결과를 들고 다시 올라옵니다. 각 계층은 자기 일만 합니다.

1. **CLI** (`cli.py`): 명령과 옵션을 해석하고, 대화형으로 입력을 받고, 결과를 화면에 출력합니다.
2. **서비스** (`services.py`): 입력을 검증하고 검색·요약·예산 계산 같은 업무 규칙을 처리합니다.
3. **저장소** (`repository.py`): JSONL 파일을 한 줄씩 읽고(제너레이터), 수정할 때는 임시 파일에 쓴 뒤 한 번에 교체합니다.
4. **data 폴더**: `transactions.jsonl` · `categories.jsonl` · `budgets.jsonl` 에 영구 저장됩니다.
- **모델** (`models.py`)은 모든 계층이 함께 쓰는 데이터 모양(dataclass)이고, **데코레이터** (`decorators.py`)는 CLI 명령을 감싸 오류 안내·로그·시간 측정을 대신합니다.

| 계층 | 비유 | 하지 않는 일 |
|---|---|---|
| CLI | 안내 데스크 | 계산, 파일 처리 |
| 서비스 | 설계 검토팀 | 화면 출력, 파일 형식 |
| 저장소 | 자재 창고 관리자 | 업무 규칙 판단 |
| 모델 | 부재 일람표 | 아무 동작도 하지 않고 모양만 정의 |

### 1-2. 명령 하나가 실행되는 순서

1. `python -m budget_app add` → `__main__.py`가 `main()`을 부르고, 돌려받은 숫자를 종료 코드로 넘깁니다.
2. `main()`이 argparse로 명령을 해석합니다. 옵션이 틀리면 `[오류]`+`[힌트]`를 출력하고 종료 코드 **2**로 끝납니다.
3. `initialize()`가 저장 파일 3개와 기본 카테고리를 준비합니다(첫 실행일 때만 생성).
4. 데코레이터로 감싼 명령 함수(`cmd_add`)가 실행되고, 서비스가 입력을 검증한 뒤 저장소에 저장합니다.
5. 검증 실패 같은 예상된 오류는 `AppError`로 올라와 `[오류]`+`[힌트]`로 출력되고 종료 코드 **1**, 성공하면 **0**입니다.

## 2. 사용 기술

| 분류 | 사용 기술 | 쓰인 곳 |
|---|---|---|
| 언어 | Python 3.10 이상 | 전체 |
| 명령줄 | `argparse` (하위 명령, `--help` 자동 생성) | `budget_app/cli.py` |
| 데이터 모델 | `dataclasses` (`@dataclass`, `field`, `replace`) | `budget_app/models.py` |
| 타입 힌트 | `typing` (`Literal`, `ParamSpec`, `TypeVar`), `X \| None` | 전체 |
| 파일 저장 | `json` (JSONL), `os.replace`, `tempfile` | `budget_app/repository.py` |
| CSV | `csv.DictReader` / `csv.DictWriter` | `budget_app/services.py` |
| 집계 | `heapq.nlargest`, `collections.defaultdict` | `budget_app/services.py` |
| 공통 기능 | `functools.wraps`, `logging`, `time.perf_counter` | `budget_app/decorators.py` |
| 표 출력 | `unicodedata.east_asian_width` | `budget_app/formatter.py` |
| 테스트 | `unittest`, `unittest.mock` | `tests/test_budget_app.py` |

## 3. 실행 방법

### 3-1. 준비

```bash
python --version          # 3.10 이상인지 확인 (윈도우는 py --version 도 가능)
cd 미션2-1_용돈기입장       # budget_app 폴더가 보이는 위치로 이동
```

설치할 외부 라이브러리는 없습니다.

### 3-2. 첫 실행

```bash
python -m budget_app --help              # 전체 명령 목록
python -m budget_app category list       # 첫 실행: data 폴더와 파일 3개, 기본 카테고리 자동 생성
python -m budget_app add                 # 거래 추가 (대화형)
python -m budget_app list --limit 5      # 최신 5건
```

첫 실행 화면에는 아래 안내가 나옵니다.

```text
[안내] 거래 파일을 새로 만들었습니다: data/transactions.jsonl
[안내] 예산 파일을 새로 만들었습니다: data/budgets.jsonl
[안내] 기본 카테고리를 만들었습니다: food, transport, rent, salary, etc
```

### 3-3. 테스트 실행

```bash
python -m unittest discover -s tests -v
```

### 3-4. 공통 옵션

| 옵션 | 설명 | 예 |
|---|---|---|
| `--help` | 모든 명령·하위 명령의 사용법 출력 | `python -m budget_app summary --help` |
| `--data-dir 폴더` | 저장 폴더 변경 (기본 `./data`) | `python -m budget_app list --data-dir D:/가계부` |
| 환경 변수 `BUDGET_APP_TIMING=1` | 명령 실행 시간을 화면에도 표시 | `BUDGET_APP_TIMING=1 python -m budget_app list` |

## 4. 폴더 구조·모듈 책임

### 4-1. 폴더 구조

```text
미션2-1_용돈기입장/
├─ budget_app/
│  ├─ __init__.py      패키지 소개
│  ├─ __main__.py      실행 입구 (python -m budget_app)
│  ├─ cli.py           CLI 계층: argparse, 대화형 입력, 출력
│  ├─ services.py      서비스 계층: 업무 규칙, 요약, CSV 입출력
│  ├─ repository.py    저장소 계층: JSONL 읽기/쓰기, 백업
│  ├─ models.py        모델 계층: dataclass 7개
│  ├─ decorators.py    데코레이터 3개
│  ├─ validators.py    입력 검증 함수
│  ├─ formatter.py     표 정렬 출력
│  └─ errors.py        오류 클래스 (원인 + 힌트)
├─ data/               실행하면 자동 생성 (저장 파일)
├─ samples/
│  └─ import_sample.csv  import 연습용 CSV (오류 줄 2개 포함)
├─ screenshots/        실행 화면 캡처 5장
├─ tests/
│  └─ test_budget_app.py 자동 테스트 18개
└─ README.md
```

### 4-2. 모듈별 책임

| 계층 | 파일 | 책임 | 주요 클래스·함수 |
|---|---|---|---|
| 실행 입구 | `budget_app/__main__.py` | `main()` 결과를 종료 코드로 넘김 | `sys.exit(main())` |
| CLI | `budget_app/cli.py` | 명령 해석, 대화형 입력, 출력 | `build_parser`, `ask`, `cmd_*`, `main` |
| 서비스 | `budget_app/services.py` | 검증·검색·요약·예산·카테고리 규칙, CSV | `BudgetService`, `latest_first` |
| 저장소 | `budget_app/repository.py` | 파일 I/O, 스트리밍, 원자적 교체, 백업 | `JsonlFile`, `TransactionRepository`, `CategoryStore`, `BudgetStore` |
| 모델 | `budget_app/models.py` | 데이터 모양 정의 | `Transaction`, `Budget`, `SearchCriteria`, `MonthlySummary` |
| 공통 | `budget_app/decorators.py` | 예외 처리·로그·시간 측정 | `handle_errors`, `log_execution`, `measure_time` |
| 공통 | `budget_app/validators.py` | 입력값 검사 | `parse_date`, `parse_amount`, `parse_type` |
| 공통 | `budget_app/formatter.py` | 한글 폭을 고려한 표 출력 | `format_table`, `display_width` |
| 공통 | `budget_app/errors.py` | 오류 양식 (원인 + 힌트) | `AppError`와 자식 4개 |

클래스는 오류 클래스를 빼고 **14개**입니다 (dataclass 7개 + 저장소 5개 + `BudgetService` + `KoreanArgumentParser`).

## 5. 학습 목표별 설명

### 5-1. 파일 기반 저장과 CRUD·검색·요약·입출력

**한 줄 답:** 거래 1건을 JSON 한 줄로 파일 끝에 붙여 저장(Create)하고, 읽기·검색·요약은 파일을 한 줄씩 훑어서(Read), 수정·삭제는 임시 파일에 새로 쓴 뒤 원본과 한 번에 바꿔 끼웁니다(Update/Delete).

**비유:** 현장 작업일지입니다. 새 기록은 마지막 장에 덧붙이고, 고칠 때는 새 일지에 옮겨 적은 다음 책장에서 옛 일지와 통째로 바꿉니다. 옮겨 적다가 멈춰도 옛 일지는 멀쩡합니다.

수정 흐름: 원본을 한 줄씩 읽기 → id가 같은 줄만 새 값으로 바꿔 임시 파일(`.tmp`)에 쓰기 → `fsync`로 디스크 기록 확인 → `os.replace`로 원본과 한 번에 교체.

```python
# budget_app/repository.py — 원자적 교체
fd, tmp_name = tempfile.mkstemp(..., dir=self.path.parent)   # 같은 폴더에 임시 파일
with os.fdopen(fd, "w", encoding="utf-8") as tmp:
    for record in records:
        tmp.write(json.dumps(record, ensure_ascii=False) + "\n")
    os.fsync(tmp.fileno())
os.replace(tmp_name, self.path)                               # 옛 파일 ↔ 새 파일
```

| 기능 | 방법 | 적용위치 |
|---|---|---|
| Create | 파일 끝에 한 줄 추가 (`"a"` 모드) | `budget_app/repository.py` 98~113 |
| Read | 한 줄씩 `yield` | `budget_app/repository.py` 70~96, 152~158 |
| Update | 바꾼 줄을 포함해 임시 파일에 다시 쓰고 교체 | `budget_app/repository.py` 188~197 |
| Delete | 해당 줄만 빼고 다시 쓰고 교체 | `budget_app/repository.py` 199~203 |
| 원자적 교체 | `mkstemp` → `fsync` → `os.replace` | `budget_app/repository.py` 115~140 |
| 검색 | `SearchCriteria.matches()`로 조건 AND 결합 | `budget_app/models.py` 118~133 |
| 월별 요약 | 한 건씩 흘리며 합계만 누적 | `budget_app/services.py` 230~254 |
| CSV 입출력 | `csv.DictReader` / `csv.DictWriter` | `budget_app/services.py` 265~329 |

### 5-2. 계층(모델/저장소/서비스/CLI)별 책임

**한 줄 답:** CLI는 사람과 대화만, 서비스는 규칙과 계산만, 저장소는 파일만, 모델은 데이터 모양만 맡습니다. 그래서 저장 형식을 CSV로 바꿔도 `repository.py`만 고치면 되고, 화면 문구를 바꿔도 `cli.py`만 고치면 됩니다.

**비유:** 건설 현장의 공종 분리입니다. 안내 데스크(CLI)가 민원을 받고, 설계 검토팀(서비스)이 규정을 확인하고, 자재 창고(저장소)가 꺼내고 넣습니다. 모두 같은 부재 일람표(모델)를 봅니다.

```python
# budget_app/cli.py — CLI는 서비스에 일을 맡기고 출력만 한다
tx = svc.add_transaction(date, tx_type, category, amount, memo, tags)
print(f"[저장 완료] id={tx.id}")

# budget_app/services.py — 서비스는 검증하고 저장소에 맡긴다
tx = Transaction(id=self.transactions.next_id(), type=parse_type(tx_type), ...)
self.transactions.add(tx)
```

| 계층 | 적용위치 |
|---|---|
| 모델 | `budget_app/models.py` 24~169 |
| 저장소 | `budget_app/repository.py` 50~307 |
| 서비스 | `budget_app/services.py` 61~367 |
| CLI | `budget_app/cli.py` 54~471 |

### 5-3. yield 제너레이터 스트리밍

**한 줄 답:** `yield`는 값을 하나 넘겨주고 그 자리에서 잠시 멈췄다가, 다음 값을 달라고 할 때 이어서 실행합니다. 그래서 파일을 한 줄씩만 메모리에 올려 처리할 수 있고, 파일이 아무리 커져도 메모리 사용량이 거의 늘지 않습니다.

**비유:** 컨베이어 벨트입니다. 자재 100만 개를 한꺼번에 작업장에 쏟아 놓지 않고(리스트), 벨트에 하나씩 흘려보내며 검사합니다(제너레이터). 작업장(메모리)은 늘 한 개만큼만 차지합니다.

흐름: 파일 → `iter_records()`가 한 줄씩 `yield` → `iter_all()`이 `Transaction`으로 바꿔 `yield` → `iter_matching()`이 조건에 맞는 것만 통과 → `heapq.nlargest(N)`이 최신 N건만 들고 있음 → 출력.

```python
# budget_app/repository.py
def iter_records(self) -> Iterator[dict[str, Any]]:
    with self.path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):   # 파일도 한 줄씩 읽는 반복자
            ...
            yield json.loads(line)                     # 한 건 넘기고 멈춤

# budget_app/services.py — 최신 N건만 남기는 '작은 바구니'
return heapq.nlargest(limit, txs, key=lambda t: t.sort_key)
```

직접 측정한 결과 (거래 30만 건, 파일 40MB, `list --limit 10`과 같은 작업)

| 방식 | 최대 메모리 | 결과 |
|---|---|---|
| 제너레이터 + `heapq.nlargest` | **약 0.06MB** | 최신 10건 |
| `list()`로 통째로 읽고 정렬 | 약 190MB | 최신 10건 (같은 결과) |

| 제너레이터 사용처 | 적용위치 |
|---|---|
| 파일 한 줄씩 읽기 | `budget_app/repository.py` 70~96 |
| 거래 객체로 변환 | `budget_app/repository.py` 152~158 |
| 수정·삭제 시 읽으면서 바로 쓰기 | `budget_app/repository.py` 188~221 |
| 검색 조건 필터 (제너레이터 표현식) | `budget_app/services.py` 220~222 |
| 최신 N건 고르기 | `budget_app/services.py` 50~58 |
| 월별 합계 누적 | `budget_app/services.py` 230~254 |

### 5-4. 데코레이터로 공통 관심사 분리

**한 줄 답:** 오류 안내·로그·시간 측정은 모든 명령에 똑같이 필요하므로, 명령 함수 안에 반복해서 쓰지 않고 데코레이터로 한 번만 만들어 `@` 한 줄로 감쌌습니다. 명령 함수는 자기 일만 남아 짧아지고, 공통 규칙을 바꿀 때는 `decorators.py` 한 곳만 고치면 됩니다.

**비유:** 현장 안전관리 절차입니다. 용접이든 배관이든 작업 전 점검, 작업일지 기록, 사고 보고 절차는 같습니다. 안전관리자(데코레이터)가 모든 작업을 감싸서 대신 챙기니, 작업자(명령 함수)는 작업에만 집중합니다.

감싸는 순서: `@handle_errors`(가장 바깥, 오류를 원인+힌트로 출력) → `@log_execution`(시작·완료·실패 기록) → `@measure_time`(소요 시간 기록) → 명령 본문. 성공하면 종료 코드 0, `AppError`가 나면 `[오류]`+`[힌트]` 출력 후 종료 코드 1.

```python
# budget_app/decorators.py
def handle_errors(func: Callable[P, int]) -> Callable[P, int]:
    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except AppError as exc:
            print(f"[오류] {exc.message}", file=sys.stderr)
            print(f"[힌트] {exc.hint}", file=sys.stderr)
            return exc.exit_code
    return wrapper

# budget_app/cli.py — 적용
@log_execution
@measure_time
def cmd_add(args: argparse.Namespace, svc: BudgetService) -> int: ...
```

| 데코레이터 | 하는 일 | 정의 | 적용 |
|---|---|---|---|
| `handle_errors` | 예외 → `[오류]`+`[힌트]`, 종료 코드 반환, 스택트레이스는 로그로만 | `budget_app/decorators.py` 35~65 | `budget_app/cli.py` 459 |
| `log_execution` | 시작·완료·실패를 `data/app.log`에 기록 | `budget_app/decorators.py` 68~82 | `budget_app/cli.py` 194 외 모든 `cmd_*` |
| `measure_time` | `time.perf_counter`로 소요 시간 기록 | `budget_app/decorators.py` 85~101 | `budget_app/cli.py` 195 외 모든 `cmd_*` |

### 5-5. 타입 힌트로 입출력 계약 명확히 하기

**한 줄 답:** 함수가 무엇을 받고 무엇을 돌려주는지 코드에 적어 두면, 읽는 사람은 본문을 안 봐도 쓰는 법을 알고, VS Code(Pylance)나 mypy가 잘못된 값을 실행 전에 잡아 줍니다.

**비유:** 자재 발주서의 규격란입니다. "SUS304, 두께 6mm"라고 적혀 있으면 다른 자재가 들어왔을 때 입고 단계에서 바로 걸러집니다.

```python
# budget_app/models.py — 허용 값을 두 개로 못 박음
TransactionType = Literal["income", "expense"]

# budget_app/repository.py — '거래를 하나씩 내주는 반복자'를 돌려준다는 계약
def iter_all(self) -> Iterator[Transaction]: ...

# budget_app/repository.py — 예산이 없으면 None일 수 있다는 계약
def get(self, month: str) -> Budget | None: ...

# budget_app/services.py — (수정 전, 수정 후) 두 개를 돌려준다는 계약
def update_transaction(self, tx_id: str, *, amount: str | int | None = None, ...) -> tuple[Transaction, Transaction]: ...
```

| 타입 힌트 | 얻는 이점 | 적용위치 |
|---|---|---|
| `Literal["income", "expense"]` | 오타(`"expence"`)를 편집기가 표시 | `budget_app/models.py` 17 |
| `Iterator[Transaction]` | 리스트가 아니라 하나씩 나오는 값임을 알림 | `budget_app/repository.py` 152 |
| `Budget \| None` | 호출하는 쪽에서 None 처리를 잊지 않게 함 | `budget_app/repository.py` 263 |
| `tuple[Transaction, Transaction]` | 돌려받는 값의 개수·순서가 분명함 | `budget_app/services.py` 178~189 |
| `ParamSpec`, `TypeVar` | 데코레이터로 감싸도 원래 함수의 인자·반환 타입 유지 | `budget_app/decorators.py` 28~29 |
| `@dataclass` 필드 타입 | 데이터 구조 자체가 계약서 | `budget_app/models.py` 24~36 |

## 6. 명령·저장 형식

### 6-1. 명령 목록

| 번호 | 명령 | 입력 | 출력 | 적용위치 |
|---|---|---|---|---|
| 1 | `add` | 대화형: 날짜, 타입, 카테고리, 금액, 메모, 태그 | `[저장 완료] id=TX-000001` | `budget_app/cli.py` 196 |
| 2 | `list` | `--limit N` (기본 10) | 최신순 표 | `budget_app/cli.py` 212 |
| 3 | `search` | `--from` `--to` `--category` `--type` `-q` `--tag` `--limit` | 조건에 맞는 거래 (최신순) | `budget_app/cli.py` 237 |
| 4 | `summary` | `--month YYYY-MM` `--top N` (기본 3) | 총수입·총지출·잔액·TOP N·예산 사용률 | `budget_app/cli.py` 251 |
| 5 | `budget set` / `budget list` | `--month` `--amount` | 저장 성공 메시지 / 예산 목록 | `budget_app/cli.py` 280, 288 |
| 6 | `category add` / `list` / `remove` | `--name` (add는 생략 시 대화형), `--replace` | 추가·목록·삭제 결과 | `budget_app/cli.py` 299, 308, 316 |
| 7 | `update` | `--id` + 바꿀 항목 옵션 | 수정 전/후 비교표 | `budget_app/cli.py` 326 |
| 8 | `delete` | `--id` | 삭제 성공 / 없는 id 오류 | `budget_app/cli.py` 341 |
| 9 | `import` / `export` | `--from CSV` / `--out CSV` + `--month` 또는 `--from`·`--to` | 처리 건수 | `budget_app/cli.py` 349, 359 |
| 보너스 | `backup` | 없음 | 타임스탬프 백업 폴더 | `budget_app/cli.py` 379 |
| 보너스 | `recurring add` / `list` / `remove` / `apply` | `--name` `--type` `--category` `--amount` `--day` / `--month` | 반복 규칙, 자동 생성 결과 | `budget_app/cli.py` 387~420 |

### 6-2. 주요 명령 예시

```bash
# 거래 추가 (대화형)
python -m budget_app add

# 목록·검색
python -m budget_app list --limit 3
python -m budget_app search --from 2024-01-01 --to 2024-01-31 --type expense
python -m budget_app search --category food -q 점심 --tag meal

# 예산·요약
python -m budget_app budget set --month 2024-01 --amount 500000
python -m budget_app summary --month 2024-01 --top 3

# 카테고리
python -m budget_app category add --name cafe
python -m budget_app category list
python -m budget_app category remove --name cafe
python -m budget_app category remove --name food --replace etc   # 사용 중이면 대체 카테고리로 옮긴 뒤 삭제

# 수정·삭제
python -m budget_app update --id TX-000012 --amount 20000 --memo "저녁"
python -m budget_app update --id TX-000012 --tags ""             # 태그 지우기
python -m budget_app delete --id TX-000012

# CSV 입출력
python -m budget_app export --out export.csv --month 2024-01
python -m budget_app export --out q1.csv --from 2024-01-01 --to 2024-03-31
python -m budget_app import --from samples/import_sample.csv

# 보너스
python -m budget_app backup
python -m budget_app recurring add --name 월세 --type expense --category rent --amount 500000 --day 25
python -m budget_app recurring apply --month 2024-02
```

### 6-3. 저장 파일 위치·형식

저장 형식은 **JSONL**(JSON Lines: 한 줄에 JSON 객체 1개)이며, 기본 위치는 실행한 폴더의 `./data` 입니다. `--data-dir`로 바꿀 수 있습니다. 모든 파일은 UTF-8입니다.

| 파일 | 내용 | 한 줄 예시 |
|---|---|---|
| `data/transactions.jsonl` | 거래 내역 (필수) | `{"id": "TX-000001", "type": "expense", "date": "2024-01-15", "amount": 15000, "category": "food", "memo": "점심", "tags": ["meal"]}` |
| `data/categories.jsonl` | 카테고리 (필수) | `{"name": "food"}` |
| `data/budgets.jsonl` | 월 예산 (필수) | `{"month": "2024-01", "amount": 500000}` |
| `data/recurring.jsonl` | 반복 규칙 (보너스) | `{"name": "월세", "type": "expense", "category": "rent", "amount": 500000, "day": 25, "memo": ""}` |
| `data/app.log` | 실행 로그 (시작·완료·소요 시간·오류 상세) | `2026-12-18 08:36:14 INFO 완료: cmd_add` |
| `data/backups/backup_YYYYMMDD_HHMMSS/` | 백업 (보너스) | 위 `.jsonl` 파일 복사본 |

거래(Transaction) 필드 규칙

| 필드 | 타입 | 규칙 |
|---|---|---|
| `id` | 문자열 | `TX-` + 6자리 번호, 자동 발급, 유일 |
| `type` | 문자열 | `income` 또는 `expense` |
| `date` | 문자열 | `YYYY-MM-DD`, 실제 있는 날짜 |
| `amount` | 정수 | 1 이상 (쉼표 입력 허용: `15,000`) |
| `category` | 문자열 | 등록된 카테고리만 |
| `memo` | 문자열 | 선택 |
| `tags` | 문자열 목록 | 선택, 입력은 쉼표 구분 |

### 6-4. import/export CSV 스키마

| column | required | 설명 |
|---|---|---|
| `date` | Y | `YYYY-MM-DD` |
| `type` | Y | `income` / `expense` |
| `category` | Y | 등록된 카테고리 |
| `amount` | Y | 양수 정수 |
| `memo` | N | 문자열 |
| `tags` | N | 쉼표(,) 구분 문자열 (CSV 안에서는 `"meal,family"`처럼 큰따옴표로 감쌈) |

- 공통: UTF-8, 첫 줄 헤더 포함. export는 엑셀에서 한글이 깨지지 않도록 BOM이 붙은 UTF-8(`utf-8-sig`)로 저장하고, import는 BOM이 있든 없든 읽습니다.
- import: 줄마다 검증해 틀린 줄은 건너뛰고 이유를 출력합니다(`imported=5, skipped=2`). 검사가 끝난 뒤 한 번에 추가하므로 반쪽만 들어가는 일이 없습니다. id는 새로 발급됩니다.
- export: `--month` 또는 `--from`/`--to` 중 하나 이상이 필수이며, 둘 다 주면 겹치는 기간만 내보냅니다. 날짜 오름차순으로 저장합니다.

```csv
date,type,category,amount,memo,tags
2024-01-01,income,salary,3000000,1월 월급,salary
2024-01-09,expense,food,33000,가족 외식,"meal,family"
```

### 6-5. 동작 정책 (고정 사항)

| 항목 | 선택 | 설명 |
|---|---|---|
| 저장 형식 | JSONL | 한 줄 = 1건이라 한 줄씩 스트리밍하기 쉽고, 태그 목록을 그대로 저장 |
| 빈 카테고리 파일 | 안 A: 기본 카테고리 자동 생성 | `food, transport, rent, salary, etc` |
| update 방식 | 안 A: **옵션 방식** | `update --id <id> [--date] [--type] [--category] [--amount] [--memo] [--tags]`, 바꿀 항목만 지정 |
| 사용 중 카테고리 삭제 | 기본은 막음, `--replace`로 대체 | 대체 카테고리로 거래를 옮긴 뒤 삭제 |
| update/delete 저장 | 임시 파일 → `os.replace` 원자적 교체 | 중간에 멈춰도 원본이 반쪽 나지 않음 |
| 최신순 기준 | 날짜 내림차순, 같은 날짜는 id 큰 순 | |

| 종료 코드 | 의미 | 예 |
|---|---|---|
| 0 | 정상 종료 | 저장·조회 성공, `--help` |
| 1 | 실행 중 오류 (입력·데이터·파일) | 없는 id, 사용 중 카테고리 삭제, 잘못된 날짜 |
| 2 | 명령·옵션 사용법 오류 | 없는 옵션 `--limitt` |
| 130 | Ctrl+C로 중단 | 대화형 입력 중 취소 |

## 7. 스크린샷

### 7-1. add · list (재입력과 최신순 목록)

![add와 list 실행 화면](screenshots/01_add_list.png)

### 7-2. category · budget · summary (카테고리 보호, 예산 초과 경고)

![category budget summary 실행 화면](screenshots/02_category_budget_summary.png)

### 7-3. search · update · delete · export · import

![search update delete export import 실행 화면](screenshots/03_search_update_csv.png)

### 7-4. 오류 안내와 보너스 기능

![오류 안내와 보너스 기능 실행 화면](screenshots/04_errors_bonus.png)

### 7-5. 자동 테스트 18개 통과

![자동 테스트 실행 화면](screenshots/05_tests.png)

## 8. 요구사항 체크표

### 8-1. 최종 결과물 (기능 10가지)

| 번호 | 요구사항 | 결과 | 적용위치 |
|---|---|---|---|
| 1 | add: 대화형 입력, 저장 성공 메시지 + id | ✅ | `budget_app/cli.py` 196 |
| 2 | list: `--limit`, 최신순, 스트리밍 | ✅ | `budget_app/cli.py` 212, `budget_app/services.py` 50 |
| 3 | search: `--from` `--to` `--category` `--type` `-q` `--tag`, 최신순 | ✅ | `budget_app/cli.py` 237 |
| 4 | summary: 총수입·총지출·잔액, TOP N, 데이터 없음 표시 | ✅ | `budget_app/cli.py` 251 |
| 5 | budget set, summary에 사용률·초과 경고 | ✅ | `budget_app/cli.py` 280, 264~267 |
| 6 | category add/list/remove, 사용 중 처리 | ✅ | `budget_app/services.py` 129~150 |
| 7 | update: 옵션 방식 고정, 없는 id 처리 | ✅ | `budget_app/services.py` 178~211 |
| 8 | delete `--id`, 없는 id 처리 | ✅ | `budget_app/repository.py` 175~203 |
| 9 | import `--from` / export `--out` + 기간 필수, 처리 건수 | ✅ | `budget_app/services.py` 265~329 |
| 10 | 저장 파일 3개 이상, README(실행법·저장 위치/형식·명령 예시·CSV 스키마) | ✅ | 이 문서 3장·6장 |

### 8-2. 기능 요구 사항

| 요구사항 | 결과 | 적용위치 |
|---|---|---|
| `python -m budget_app <command>` 실행 | ✅ | `budget_app/__main__.py` 12 |
| 모든 명령 `--help` | ✅ | argparse 자동 (테스트 `test_every_command_has_help`) |
| 입력 기본은 대화형, 조회 계열은 옵션 방식 | ✅ | `budget_app/cli.py` 173~182 |
| 옵션 표기 `--` 통일 | ✅ | `budget_app/cli.py` 54~163 |
| dataclass 모델, 클래스 2개 이상 | ✅ (14개) | `budget_app/models.py` |
| 입력 검증: 날짜·음수/0·type·카테고리 → 재입력 | ✅ | `budget_app/validators.py`, `budget_app/cli.py` 173 |
| JSONL, 파일 3개, `./data`, `--data-dir` | ✅ | `budget_app/repository.py` 39~42, `budget_app/cli.py` 58 |
| 첫 실행 자동 생성 + 안내, 기본 카테고리(안 A) | ✅ | `budget_app/services.py` 90~102 |
| update/delete 안정성 (원자적 교체) | ✅ | `budget_app/repository.py` 115~140 |
| 데코레이터 1개 이상 실제 적용 | ✅ (3개) | `budget_app/decorators.py` |
| 오류는 원인 + 힌트, 스택트레이스 없음 | ✅ | `budget_app/decorators.py` 35~65 |
| 정상 0, 오류 0이 아닌 값 | ✅ | 6-5 종료 코드 표 |
| 모듈 3개 이상 분리 | ✅ (파일 10개) | 4-2 표 |

### 8-3. 제약 사항

| 제약 | 결과 | 확인 방법 |
|---|---|---|
| Python 3.10 이상 | ✅ | 3.10.20, 3.13 에서 테스트 18개 통과 |
| 표준 라이브러리만 | ✅ | `import` 문에 외부 패키지 없음 |
| 옵션 `--` 통일 | ✅ | 짧은 별칭은 `-q`, `-h` 뿐 (긴 이름 `--q`, `--help`도 제공) |
| 스택트레이스 출력 금지 | ✅ | 예상 못한 오류도 화면엔 2줄, 상세는 `data/app.log` |

### 8-4. 보너스 과제

| 보너스 | 결과 | 적용위치 |
|---|---|---|
| 백업 (`backup`) | ✅ | `budget_app/repository.py` 292 |
| 반복 내역 (`recurring`) | ✅ | `budget_app/services.py` 335~367 |
| 표 정렬 출력 (외부 라이브러리 없이) | ✅ | `budget_app/formatter.py` |
| 저장 원자성 강화 (임시 파일 + rename) | ✅ | `budget_app/repository.py` 115~140 |

## 9. 용어·명령어 정리

### 9-1. 용어 사전

| 분류 | 용어 | 한 줄 뜻 | 비유 | 적용위치 |
|---|---|---|---|---|
| 저장 | JSONL | 한 줄에 JSON 객체 1개씩 적는 텍스트 형식 | 한 줄에 한 건씩 쓰는 작업일지 | `budget_app/repository.py` 39~42 |
| 저장 | CRUD | 생성·조회·수정·삭제 4가지 기본 작업 | 자재 입고·조회·교체·폐기 | 5-1 표 |
| 저장 | 원자적 교체 | 다 쓴 새 파일과 원본을 한 번에 바꿔 끼우기 | 바이패스 깔고 밸브 한 번에 전환 | `budget_app/repository.py` 130 |
| 저장 | 임시 파일 | 작업 중간 결과를 잠시 두는 파일 | 가설 배관 | `budget_app/repository.py` 123 |
| 저장 | BOM | UTF-8 파일 맨 앞의 보이지 않는 표시 | 도면의 표제란 마크 | `budget_app/services.py` 317 |
| 구조 | 계층(Layer) | 역할별로 나눈 코드 묶음 | 공종 분리 | 4-2 표 |
| 구조 | 모듈 | `.py` 파일 하나 | 도면 한 장 | `budget_app/` |
| 구조 | 패키지 | 모듈을 묶은 폴더 (`__init__.py` 포함) | 도면철 | `budget_app/__init__.py` |
| 구조 | 클래스 | 데이터와 기능을 묶은 설계도 | 표준 상세도 | `budget_app/services.py` 61 |
| 구조 | dataclass | 필드만 적으면 기본 기능을 자동 생성하는 클래스 | 부재 일람표 | `budget_app/models.py` 24 |
| 파이썬 | 제너레이터 | `yield`로 값을 하나씩 내주는 함수 | 컨베이어 벨트 | `budget_app/repository.py` 86 |
| 파이썬 | `yield` | 값을 넘기고 잠시 멈추는 키워드 | 벨트에 자재 하나 올리고 대기 | `budget_app/repository.py` 86, 156 |
| 파이썬 | 스트리밍 | 데이터를 조금씩 흘려 처리 | 배관으로 유체를 흘려보냄 | 5-3 |
| 파이썬 | 데코레이터 | 함수를 감싸 기능을 덧붙이는 함수 | 안전관리 절차 | `budget_app/decorators.py` |
| 파이썬 | `functools.wraps` | 감싼 함수의 이름·설명을 유지 | 명판을 새 외함에 옮겨 붙임 | `budget_app/decorators.py` 41 |
| 파이썬 | 타입 힌트 | 변수·함수의 값 종류를 적은 표시 | 발주서 규격란 | 5-5 표 |
| 파이썬 | `Literal` | 허용 값을 몇 개로 못 박는 타입 | 선택지가 정해진 체크박스 | `budget_app/models.py` 17 |
| 파이썬 | 예외(Exception) | 실행 중 생긴 문제를 알리는 신호 | 부적합 보고서(NCR) | `budget_app/errors.py` |
| 파이썬 | 스택트레이스 | 오류가 난 함수 호출 경로 전체 | 사고 조사 원본 기록 | `data/app.log` |
| 파이썬 | `heapq.nlargest` | 큰 값 N개만 유지하며 고르기 | 상위 N개만 담는 바구니 | `budget_app/services.py` 58 |
| 명령줄 | CLI | 글자로 명령하는 화면 | 무전기 지시 | `budget_app/cli.py` |
| 명령줄 | argparse | 명령·옵션을 해석하는 표준 모듈 | 작업지시서 양식 | `budget_app/cli.py` 54 |
| 명령줄 | 하위 명령 | `budget set`처럼 명령 아래 명령 | 공종 아래 세부 작업 | `budget_app/cli.py` 66 |
| 명령줄 | 종료 코드 | 프로그램이 끝날 때 남기는 숫자 (0=정상) | 작업 완료 보고 코드 | `budget_app/__main__.py` 12 |
| 명령줄 | 대화형 입력 | `input()`으로 하나씩 묻고 받기 | 체크리스트 문답 | `budget_app/cli.py` 173 |
| 검증 | 입력 검증 | 값이 규칙에 맞는지 확인 | 입고 검사 | `budget_app/validators.py` |
| 검증 | 단위 테스트 | 기능별 자동 검사 코드 | 시험 시공(mock-up) | `tests/test_budget_app.py` |

### 9-2. 명령어·단축키

| 명령어 | 뜻 |
|---|---|
| `python -m budget_app --help` | 전체 사용법 |
| `python -m budget_app <명령> --help` | 명령별 사용법 |
| `python -m unittest discover -s tests -v` | 자동 테스트 실행 |
| `python --version` | 파이썬 버전 확인 |
| `cd 폴더` | 폴더 이동 |
| `type data\transactions.jsonl` (윈도우) / `cat data/transactions.jsonl` (맥·리눅스) | 저장 파일 내용 보기 |
| `echo %errorlevel%` (윈도우 cmd) / `echo $?` (맥·리눅스) | 직전 명령의 종료 코드 확인 |
| `Ctrl + C` | 실행 중 명령 중단 (종료 코드 130) |
| VS Code `` Ctrl + ` `` | 터미널 열기 |
| VS Code `Ctrl + Shift + V` | md 미리보기 |
| VS Code `F12` | 함수 정의로 이동 (타입 힌트 확인) |
