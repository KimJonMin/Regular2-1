# 나만의 용돈 기입장 (budget_app)

수입과 지출을 파일에 저장하고 검색, 월별 요약, 예산 경고, CSV 입출력까지 하는 파이썬 콘솔 가계부입니다.

| 항목 | 내용 |
|---|---|
| 미션 | 코디세이 정규과정 2-1 · 나만의 용돈 기입장 프로그램 만들기 |
| 사용 기술 | Python 3.10 이상, 표준 라이브러리만 사용 (`argparse` · `dataclasses` · `json` · `csv` · `typing` · `unittest`) |
| 저장소 URL | GitHub 업로드 후 기입 |

## 1. 실행 방법

### 1-1. 실행

1. `python --version`으로 3.10 이상인지 확인합니다. 설치할 외부 라이브러리는 없습니다.
2. `budget_app` 폴더가 보이는 위치에서 `python -m budget_app --help`를 실행합니다. 모든 명령은 `--help`로 사용법을 볼 수 있습니다.
3. 처음 실행하면 `./data` 폴더에 저장 파일 3개와 기본 카테고리(food, transport, rent, salary, etc)가 자동으로 만들어집니다.
4. 자동 테스트는 `python -m unittest discover -s tests -v`로 실행합니다 (18개).

### 1-2. 주요 명령 예시

```bash
python -m budget_app add                                    # 거래 추가 (대화형 입력)
python -m budget_app list --limit 3                         # 최신순 목록
python -m budget_app search --from 2024-01-01 --to 2024-01-31 --type expense
python -m budget_app search --category food -q 점심 --tag meal
python -m budget_app budget set --month 2024-01 --amount 500000
python -m budget_app summary --month 2024-01 --top 3        # 총수입·총지출·잔액·TOP N·예산 사용률
python -m budget_app category add --name cafe
python -m budget_app category list
python -m budget_app category remove --name food --replace etc
python -m budget_app update --id TX-000012 --amount 20000 --memo "저녁"
python -m budget_app delete --id TX-000012
python -m budget_app export --out export.csv --month 2024-01
python -m budget_app import --from samples/import_sample.csv
python -m budget_app backup                                 # 보너스: 백업
python -m budget_app recurring apply --month 2024-02        # 보너스: 반복 내역 생성
```

### 1-3. 저장 파일 위치·형식

저장 형식은 **JSONL**(한 줄에 JSON 1건, UTF-8)이고, 기본 위치는 실행한 폴더의 `./data`입니다. `--data-dir 폴더`로 바꿀 수 있습니다.

| 파일 | 내용 | 한 줄 예시 |
|---|---|---|
| `data/transactions.jsonl` | 거래 내역 | `{"id": "TX-000001", "type": "expense", "date": "2024-01-15", "amount": 15000, "category": "food", "memo": "점심", "tags": ["meal"]}` |
| `data/categories.jsonl` | 카테고리 | `{"name": "food"}` |
| `data/budgets.jsonl` | 월 예산 | `{"month": "2024-01", "amount": 500000}` |
| `data/recurring.jsonl` | 반복 규칙 (보너스) | `{"name": "월세", "type": "expense", "category": "rent", "amount": 500000, "day": 25, "memo": ""}` |
| `data/app.log` | 실행 로그 | `INFO 완료: cmd_add` |

### 1-4. import/export CSV 스키마

| column | required | 설명 |
|---|---|---|
| `date` | Y | `YYYY-MM-DD` |
| `type` | Y | `income` / `expense` |
| `category` | Y | 등록된 카테고리 |
| `amount` | Y | 양수 정수 |
| `memo` | N | 문자열 |
| `tags` | N | 쉼표(,) 구분 문자열 |

공통: UTF-8, 헤더 포함. export는 `--month` 또는 `--from`/`--to`가 필수이고, import는 틀린 줄을 건너뛰고 이유를 출력합니다.

### 1-5. 고정한 동작 방식

| 항목 | 방식 |
|---|---|
| update | **옵션 방식**: `update --id <id> [--date] [--type] [--category] [--amount] [--memo] [--tags]` |
| 빈 카테고리 파일 | 기본 카테고리 자동 생성 |
| 사용 중인 카테고리 삭제 | 막고 안내, `--replace 대체카테고리`를 주면 거래를 옮긴 뒤 삭제 |
| 종료 코드 | 정상 0, 실행 오류 1, 옵션 사용법 오류 2, Ctrl+C 130 |

## 2. 폴더 구조

| 경로 | 역할 |
|---|---|
| `budget_app/__main__.py` | 실행 입구 (`python -m budget_app`) |
| `budget_app/cli.py` | CLI 계층: 명령 해석, 대화형 입력, 출력 |
| `budget_app/services.py` | 서비스 계층: 검증·검색·요약·예산·카테고리 규칙, CSV |
| `budget_app/repository.py` | 저장소 계층: JSONL 읽기·쓰기, 원자적 교체, 백업 |
| `budget_app/models.py` | 모델 계층: `Transaction` 등 dataclass |
| `budget_app/decorators.py` | 데코레이터: 오류 안내, 실행 로그, 시간 측정 |
| `budget_app/validators.py` · `formatter.py` · `errors.py` | 입력 검증, 표 정렬 출력, 오류 클래스 |
| `samples/import_sample.csv` | import 연습용 CSV |
| `tests/test_budget_app.py` | 자동 테스트 18개 |
| `screenshots/` | 실행 화면 캡처 5장 |

## 3. 학습 목표별 설명

| 학습 목표 | 한 줄 답 | 비유 | 적용위치 |
|---|---|---|---|
| 파일 기반 저장과 CRUD·검색·요약·입출력 | 추가는 파일 끝에 한 줄을 붙이고, 조회·검색·요약은 한 줄씩 훑으며, 수정·삭제는 임시 파일에 다 쓴 뒤 `os.replace`로 한 번에 바꿔 끼웁니다. | 작업일지에 덧붙이고, 고칠 때는 새 일지로 옮겨 적어 통째로 교체 | `budget_app/repository.py` 98~140, 188~203 |
| 계층별 책임 | CLI는 입출력, 서비스는 규칙·계산, 저장소는 파일, 모델은 데이터 모양만 맡아서 한 곳을 고쳐도 다른 곳이 흔들리지 않습니다. | 안내 데스크 · 설계 검토팀 · 자재 창고 · 부재 일람표 | `budget_app/cli.py`, `budget_app/services.py`, `budget_app/repository.py`, `budget_app/models.py` |
| yield 제너레이터 스트리밍 | 한 줄 넘기고 멈추기를 반복해 메모리에 지금 한 줄만 올립니다. 30만 건 파일에서 최신 10건을 고를 때 0.06MB를 썼습니다 (통째로 읽기는 약 190MB). | 자재를 한꺼번에 쏟지 않고 컨베이어 벨트로 하나씩 | `budget_app/repository.py` 70~96, 152~158, `budget_app/services.py` 50~58 |
| 데코레이터로 공통 관심사 분리 | 오류 안내·로그·시간 측정을 데코레이터 3개로 한 번만 만들고 `@` 한 줄로 모든 명령에 붙였습니다. | 모든 작업을 감싸는 안전관리 절차 | `budget_app/decorators.py` 35~101, `budget_app/cli.py` 194~195, 459 |
| 타입 힌트로 입출력 계약 명확히 하기 | `Literal`, `Iterator[Transaction]`, `Budget \| None`처럼 받고 돌려주는 값을 적어 두어 편집기가 실수를 미리 잡아 줍니다. | 자재 발주서의 규격란 | `budget_app/models.py` 17, `budget_app/repository.py` 152, 263, `budget_app/decorators.py` 28~29 |

## 4. 스크린샷

| 화면 | 내용 |
|---|---|
| ![add와 list 실행 화면](screenshots/01_add_list.png) | add: 잘못된 입력 재입력, list: 최신순 표 |
| ![category budget summary 실행 화면](screenshots/02_category_budget_summary.png) | 사용 중 카테고리 삭제 막기, 예산 초과 경고 |
| ![search update delete export import 실행 화면](screenshots/03_search_update_csv.png) | 검색, 수정 전후 비교, 없는 id 오류, CSV 입출력 |
| ![오류 안내와 보너스 기능 실행 화면](screenshots/04_errors_bonus.png) | 원인+힌트 오류 안내, 반복 내역, 백업 |
| ![자동 테스트 실행 화면](screenshots/05_tests.png) | 자동 테스트 18개 통과 |

## 5. 요구사항 체크표

| 요구사항 | 충족 | 적용위치 |
|---|---|---|
| add: 대화형 입력, 저장 성공 메시지 + id | ✅ | `budget_app/cli.py` 196 |
| list: `--limit`, 최신순, 스트리밍 | ✅ | `budget_app/cli.py` 212, `budget_app/services.py` 50 |
| search: `--from` `--to` `--category` `--type` `-q` `--tag`, 최신순 | ✅ | `budget_app/cli.py` 237 |
| summary: 총수입·총지출·잔액, TOP N, 데이터 없음 | ✅ | `budget_app/cli.py` 251 |
| budget set, summary에 사용률·초과 경고 | ✅ | `budget_app/cli.py` 280, 264~267 |
| category add/list/remove, 사용 중 처리 | ✅ | `budget_app/services.py` 129~150 |
| update (옵션 방식 고정), 없는 id 처리 | ✅ | `budget_app/services.py` 178~211 |
| delete `--id`, 없는 id 처리 | ✅ | `budget_app/repository.py` 175~203 |
| import / export (기간 조건 필수), 처리 건수 | ✅ | `budget_app/services.py` 265~329 |
| 저장 파일 3개 이상, `./data`, `--data-dir` | ✅ | `budget_app/repository.py` 39~42, `budget_app/cli.py` 58 |
| 첫 실행 자동 생성, 기본 카테고리 | ✅ | `budget_app/services.py` 90~102 |
| dataclass 모델, 클래스 2개 이상 (14개) | ✅ | `budget_app/models.py` |
| 입력 검증 (날짜·금액·type·카테고리) → 재입력 | ✅ | `budget_app/validators.py`, `budget_app/cli.py` 173 |
| update/delete 원자적 교체 | ✅ | `budget_app/repository.py` 115~140 |
| 데코레이터 1개 이상 적용 (3개) | ✅ | `budget_app/decorators.py` |
| 오류는 원인+힌트, 스택트레이스 없음, 오류 종료 코드 0 아님 | ✅ | `budget_app/decorators.py` 35~65 |
| 모든 명령 `--help`, 옵션 `--` 통일 | ✅ | `budget_app/cli.py` 54~163 |
| 모듈 3개 이상 분리 (파일 10개) | ✅ | `budget_app/` |
| 표준 라이브러리만, Python 3.10 이상 | ✅ | 3.10 · 3.13에서 테스트 통과 |
| 보너스: 백업, 반복 내역, 표 정렬, 원자적 저장 | ✅ | `budget_app/repository.py` 292, `budget_app/services.py` 335~367, `budget_app/formatter.py` |

## 6. 핵심 용어·명령어

| 용어/명령 | 한 줄 뜻 | 적용위치 |
|---|---|---|
| JSONL | 한 줄에 JSON 객체 1개씩 적는 텍스트 형식 | `budget_app/repository.py` 39~42 |
| CRUD | 생성·조회·수정·삭제 4가지 기본 작업 | `budget_app/repository.py` 98~203 |
| 원자적 교체 | 다 쓴 임시 파일과 원본을 한 번에 바꿔 끼우기 | `budget_app/repository.py` 130 |
| 계층(Layer) | 역할별로 나눈 코드 묶음 | `budget_app/` |
| dataclass | 필드만 적으면 기본 기능을 자동으로 만드는 클래스 | `budget_app/models.py` 24 |
| 제너레이터 / `yield` | 값을 하나씩 넘기고 멈추는 함수 / 그 키워드 | `budget_app/repository.py` 86, 156 |
| `heapq.nlargest` | 큰 값 N개만 유지하며 고르기 | `budget_app/services.py` 58 |
| 데코레이터 | 함수를 감싸 공통 기능을 덧붙이는 함수 | `budget_app/decorators.py` |
| `functools.wraps` | 감싼 함수의 이름·설명 유지 | `budget_app/decorators.py` 41 |
| 타입 힌트 / `Literal` | 값의 종류를 적은 표시 / 허용 값을 못 박는 타입 | `budget_app/models.py` 17 |
| 예외 / 스택트레이스 | 실행 중 문제 신호 / 오류가 난 호출 경로 (화면 대신 `data/app.log`) | `budget_app/errors.py` |
| argparse | 명령·옵션을 해석하는 표준 모듈 | `budget_app/cli.py` 54 |
| 종료 코드 | 프로그램이 끝날 때 남기는 숫자 (0=정상) | `budget_app/__main__.py` 12 |
| `python -m budget_app <명령> --help` | 명령별 사용법 보기 | 모든 명령 |
| `python -m unittest discover -s tests -v` | 자동 테스트 실행 | `tests/test_budget_app.py` |
| `echo %errorlevel%` (윈도우) / `echo $?` (맥) | 직전 명령의 종료 코드 확인 | 터미널 |
