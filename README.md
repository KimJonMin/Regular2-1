# 나만의 용돈 기입장 (budget_app)

수입과 지출을 파일에 저장하고 검색, 월별 요약, 예산 경고, CSV 입출력까지 하는 파이썬 콘솔 가계부입니다.

| 항목 | 내용 |
|---|---|
| 미션 | 코디세이 정규과정 2-1 · 나만의 용돈 기입장 프로그램 만들기 |
| 사용 기술 | Python 3.10 이상, 표준 라이브러리만 사용 (`argparse` · `dataclasses` · `json` · `csv` · `typing` · `unittest`) |
| 저장소 URL | GitHub 업로드 후 기입 |

> **적용위치 읽는 법:** 폴더 이름이 없는 파일은 모두 `budget_app/` 안에 있습니다. `cli.py` 196행 cmd_add()는 "`budget_app/cli.py` 파일 196번째 줄에서 시작하는 cmd_add 함수"라는 뜻이고, 화살표(→)는 코드가 실행되는 순서입니다.

## 1. 실행 방법

### 1-1. 프로그램 켜기

Python 3.10 이상이면 되고, 따로 설치할 라이브러리는 없습니다. `budget_app` 폴더가 보이는 위치에서 실행합니다.

| 하고 싶은 일 | 명령 |
|---|---|
| 파이썬 버전 확인 | `python --version` |
| 전체 명령 보기 | `python -m budget_app --help` |
| 명령 하나의 사용법 보기 | `python -m budget_app add --help` |
| 자동 테스트 18개 실행 | `python -m unittest discover -s tests -v` |

명령을 한 번 실행하면 아래 순서로 코드가 움직입니다.

| 순서 | 하는 일 | 비유 | 적용위치 |
|---|---|---|---|
| ① 입장 | `python -m budget_app`이 가장 먼저 여는 파일 | 건물 정문 | `__main__.py` 12행 → `cli.py` 460행 main() |
| ② 접수 | 명령과 옵션을 해석 (`--help`도 여기서 출력) | 안내 데스크의 접수증 | `cli.py` 54행 build_parser() |
| ③ 준비 | 저장 파일 3개가 없으면 만들고 기본 카테고리 5개 생성 | 첫 출근 날 장부 꺼내 놓기 | `services.py` 90행 initialize() → `repository.py` 229행 ensure_defaults() |
| ④ 배정 | 명령에 맞는 함수를 골라 실행 | 담당 창구로 안내 | `cli.py` 471행 |
| ⑤ 보고 | 결과를 종료 코드로 알림 (정상 0) | 작업 완료 보고 | `__main__.py` 12행 |

### 1-2. 주요 명령 예시

처음 실행한 상태라면 위에서부터 한 줄씩 차례로 따라 칠 수 있습니다. 첫 줄 `add`는 날짜, 타입, 카테고리, 금액, 메모, 태그를 차례로 묻습니다.

```bash
python -m budget_app add
python -m budget_app list --limit 3
python -m budget_app search --from 2024-01-01 --to 2024-01-31 --type expense
python -m budget_app search --category food -q 점심 --tag meal
python -m budget_app summary --month 2024-01 --top 3
python -m budget_app budget set --month 2024-01 --amount 500000
python -m budget_app category add --name cafe
python -m budget_app category list
python -m budget_app category remove --name cafe
python -m budget_app update --id TX-000001 --amount 20000 --memo 저녁
python -m budget_app delete --id TX-000001
python -m budget_app import --from samples/import_sample.csv
python -m budget_app export --out export.csv --month 2024-01
```

모든 명령은 **접수(`cli.py`) → 검토(`services.py`) → 창고(`repository.py`)** 순서로 처리됩니다. 현장에서 자재 청구서를 접수하고, 규격을 검토한 뒤, 창고에서 넣고 빼는 것과 같습니다.

| 명령 | 접수: 입력받고 출력 | 검토: 규칙과 계산 | 창고: 파일 읽고 쓰기 |
|---|---|---|---|
| 1. `add` 거래 추가 | `cli.py` 196행 cmd_add() | `services.py` 153행 add_transaction() | `repository.py` 169행 add() |
| 2. `list` 최신순 목록 | `cli.py` 212행 cmd_list() | `services.py` 217행 list_transactions() | `repository.py` 152행 iter_all() |
| 3. `search` 조건 검색 | `cli.py` 237행 cmd_search() | `services.py` 224행 search() | `repository.py` 152행 iter_all() |
| 4. `summary` 월별 요약 | `cli.py` 251행 cmd_summary() | `services.py` 230행 summarize_month() | `repository.py` 152행 iter_all(), 263행 get() |
| 5. `budget set` 월 예산 저장 | `cli.py` 280행 cmd_budget_set() | `services.py` 256행 set_budget() | `repository.py` 269행 set() |
| 6. `category add` 카테고리 추가 | `cli.py` 299행 cmd_category_add() | `services.py` 118행 add_category() | `repository.py` 244행 add() |
| 6. `category list` 카테고리 목록 | `cli.py` 308행 cmd_category_list() | `services.py` 115행 list_categories() | `repository.py` 237행 list() |
| 6. `category remove` 카테고리 삭제 | `cli.py` 316행 cmd_category_remove() | `services.py` 129행 remove_category() | `repository.py` 247행 remove() |
| 7. `update` 거래 수정 | `cli.py` 326행 cmd_update() | `services.py` 178행 update_transaction() | `repository.py` 188행 update() |
| 8. `delete` 거래 삭제 | `cli.py` 341행 cmd_delete() | `services.py` 213행 delete_transaction() | `repository.py` 199행 delete() |
| 9. `import` CSV 가져오기 | `cli.py` 349행 cmd_import() | `services.py` 265행 import_csv() | `repository.py` 172행 add_many() |
| 10. `export` CSV 내보내기 | `cli.py` 359행 cmd_export() | `services.py` 312행 export_csv() | `repository.py` 152행 iter_all() |

보너스 명령은 `backup`(백업, `cli.py` 379행 cmd_backup())과 `recurring apply --month 2024-02`(반복 내역 생성, `cli.py` 420행 cmd_recurring_apply())입니다.

### 1-3. 고정한 동작 방식

미션에서 하나를 골라 문서에 고정하라고 한 항목과 종료 코드입니다.

| 항목 | 고정한 방식 | 적용위치 |
|---|---|---|
| `update` 입력 | **옵션 방식**: `update --id <id> [--date] [--type] [--category] [--amount] [--memo] [--tags]` | `cli.py` 121~128행 |
| 카테고리 파일이 비었을 때 | 기본 카테고리 자동 생성 (food, transport, rent, salary, etc) | `models.py` 21행, `repository.py` 229행 ensure_defaults() |
| 사용 중인 카테고리 삭제 | 막고 안내. `--replace 대체카테고리`를 주면 거래를 옮긴 뒤 삭제 | `services.py` 137~149행 |
| 종료 코드 0 | 정상 | `cli.py` 196행 cmd_add() 등 명령 함수의 `return 0` |
| 종료 코드 1 | 실행 오류 (원인과 힌트 출력) | `errors.py` 17행, `decorators.py` 45~50행 |
| 종료 코드 2 | 옵션 사용법 오류 | `cli.py` 51행 |
| 종료 코드 130 | Ctrl+C로 중단 | `decorators.py` 51~53행 |

## 2. 폴더 구조

### 2-1. 파일별 역할

건물로 치면 층마다 맡은 일이 다릅니다. 한 층을 고쳐도 다른 층이 흔들리지 않게 나눴습니다.

| 파일 | 계층과 역할 | 비유 | 적용위치 | 설명 |
|---|---|---|---|---| 
| `__main__.py` | 실행 입구 | 정문 | `__main__.py` 12행 | 비유: 건물의 '정문'. 들어오면 바로 안내 데스크(cli.main)로 보낸다. |
| `cli.py` | CLI: 명령 해석, 대화형 입력, 출력 | 안내 데스크 | `cli.py` 54행 build_parser(), 173행 ask(), 460행 main() | CLI(명령줄 화면) 계층: 사용자와 대화하는 '안내 데스크'. 계산이나 파일 처리는 직접 하지 않고 서비스(BudgetService)에 맡깁니다. |
| `services.py` | 서비스: 규칙, 계산, CSV 변환 | 설계 검토팀 | `services.py` 61행 BudgetService | 서비스(Service) 계층: 가계부의 '업무 규칙'을 담당한다. 비유: '설계 검토팀'입니다. 안내 데스크(CLI)가 받아 온 요청을 규칙에 맞는지 검토하고(카테고리 등록 여부, 예산 계산 등), 창고 관리자(저장소)에게 자재를 꺼내거나 넣으라고 지시합니다. |
| `repository.py` | 저장소: JSONL 읽기·쓰기, 안전한 교체 | 자재 창고 | `repository.py` 50행 JsonlFile, 143행 TransactionRepository, 223행 CategoryStore, 251행 BudgetStore | 저장소(Repository) 계층: 파일 읽기/쓰기만 책임진다. 비유: '자재 창고 관리자'입니다.|
| `models.py` | 모델: 데이터의 모양 | 부재 일람표 | `models.py` 25행 Transaction, 67행 Budget | 데이터 모델(Model) 계층: '데이터가 어떻게 생겼는지'만 정의한다. 비유: 건축 도면의 '부재 일람표'입니다. |
| `validators.py` | 날짜·금액·타입 검사 | 자재 검수 | `validators.py` 22행 parse_date(), 45행 parse_amount(), 56행 parse_type() | 입력 검증 함수 모음. 비유: 자재 '입고 검사'입니다. 규격에 안 맞는 자재(잘못된 날짜, 음수 금액)는 창고에 들어가기 전에 돌려보내고, 무엇이 문제인지와 어떻게 고치면 되는지(힌트)를 알려 줍니다. |
| `decorators.py` | 오류 안내, 실행 로그, 시간 측정 | 공통 안전관리 절차 | `decorators.py` 35행 handle_errors(), 68행 log_execution(), 85행 measure_time() | 데코레이터(Decorator): 여러 명령에 공통으로 필요한 일을 '포장지'처럼 따로 분리한다. 비유: 모든 작업에 붙는 '안전관리 절차'입니다. |
| `formatter.py` | 한글 폭까지 맞춘 표 출력 | 도면 정리 | `formatter.py` 36행 format_table() | (보너스) 콘솔 표 정렬 출력. 외부 라이브러리 없이 문자열만으로 줄을 맞춘다. |
| `errors.py` | 오류 종류 정의 (원인 + 힌트) | 하자 분류표 | `errors.py` 13행 AppError | 프로그램 전체에서 쓰는 '예상된 오류' 클래스 모음. 비유: 현장에서 쓰는 '부적합 보고서(NCR) 양식'입니다. |
| `tests/test_budget_app.py` | 자동 테스트 18개 | 준공 검사 | `tests/test_budget_app.py` 52행 TestStorage, 81행 TestCommands | 자동 테스트 (표준 라이브러리 unittest). 각 테스트는 임시 폴더를 data 폴더로 써서 실제 data/ 를 건드리지 않는다. 비유: 본 공사 전에 '시험 시공(mock-up)'을 해 보는 것. |
| `samples/import_sample.csv` | `import` 연습용 CSV | 연습용 자재 | 1행이 헤더, 7~8행이 일부러 틀린 줄 |
| `screenshots/` | 실행 화면 캡처 9장 | 준공 사진 | 4장에서 사용 |

### 2-2. 저장 파일 위치와 형식

저장 형식은 **JSONL**(한 줄에 JSON 1건, UTF-8)입니다. 작업일지처럼 한 줄이 기록 한 건이라, 추가할 때는 맨 아래에 한 줄만 덧붙이면 됩니다. 기본 위치는 실행한 폴더의 `./data`(`cli.py` 35행)이고, `--data-dir 폴더`(`cli.py` 58행)로 바꿀 수 있습니다.

| 파일 | 한 줄 예시 | 적용위치 |
|---|---|---|
| `data/transactions.jsonl` 거래 | `{"id": "TX-000001", "type": "expense", "date": "2024-01-15", "amount": 15000, "category": "food", "memo": "점심", "tags": ["meal"]}` | `repository.py` 39행, `models.py` 25행 Transaction |
| `data/categories.jsonl` 카테고리 | `{"name": "food"}` | `repository.py` 40행, 223행 CategoryStore |
| `data/budgets.jsonl` 월 예산 | `{"month": "2024-01", "amount": 500000}` | `repository.py` 41행, `models.py` 67행 Budget |
| `data/recurring.jsonl` 반복 규칙 (보너스) | `{"name": "월세", "type": "expense", "category": "rent", "amount": 500000, "day": 25, "memo": ""}` | `repository.py` 42행, `models.py` 82행 RecurringRule |
| `data/app.log` 실행 기록 | `INFO 완료: cmd_add` (앞에 날짜와 시각) | `cli.py` 38행, 439행 setup_logging() |

### 2-3. import/export CSV 스키마

CSV는 다른 프로그램과 자료를 주고받는 **납품서 양식**입니다. 칸 이름을 고정해야 서로 읽을 수 있습니다. 열 이름은 `services.py` 37행, 필수 열은 `services.py` 38행에 고정했습니다.
CSV는 Comma-Separated Values의 약자로, 직역하면 **"쉼표로 구분된 값들"**이라는 뜻
아주 복잡한 기능이 있는 파일이 아니라, 데이터를 쉼표(,)로 구분해서 한 줄씩 적어놓은 아주 단순한 텍스트 파일, 쉽게 비유하자면, **"엑셀(Excel)이나 구글 스프레드시트의 내용을 메모장에 옮겨 적은 것

| column | required | 설명 | 적용위치 (검사하는 코드) |
|---|---|---|---|
| `date` | Y | `YYYY-MM-DD` | `validators.py` 22행 parse_date() |
| `type` | Y | `income` / `expense` | `validators.py` 56행 parse_type() |
| `category` | Y | 등록된 카테고리 | `services.py` 288~289행 |
| `amount` | Y | 양수 정수 | `validators.py` 45행 parse_amount() |
| `memo` | N | 문자열 | 없음 (`services.py` 296행에서 앞뒤 공백만 제거) |
| `tags` | N | 쉼표(,) 구분 문자열 | `validators.py` 66행 parse_tags() |

- 공통: UTF-8, 첫 줄은 헤더입니다.
- `export`는 `--month` 또는 `--from`/`--to` 중 하나 이상이 필수입니다 (`cli.py` 360~364행).
- `import`는 틀린 줄을 건너뛰고 몇 번째 줄이 왜 틀렸는지 알려 줍니다 (`services.py` 299~301행).

## 3. 학습 목표별 설명

### 3-1. 파일 기반 저장과 CRUD·검색·요약·입출력

**한 줄 답:** 추가는 파일 끝에 한 줄을 붙이고, 조회·검색·요약은 한 줄씩 훑고, 수정·삭제는 새 파일에 다 쓴 뒤 한 번에 바꿔 끼웁니다.

**비유:** 작업일지와 같습니다. 새 기록은 맨 아래에 덧붙이고, 고칠 때는 새 일지에 옮겨 적어 통째로 교체합니다. 옮겨 적다가 멈춰도 원래 일지는 그대로 남습니다.

| 하는 일 | 적용위치 | 그 줄이 하는 일 |
|---|---|---|
| 추가 | `repository.py` 98행 append(), 105~108행 | 파일을 `"a"`(이어 쓰기)로 열어 한 줄 추가 |
| 조회·검색 | `services.py` 217행 list_transactions(), 224행 search() | 조건에 맞는 거래를 최신순으로 고르기 |
| 수정·삭제 | `repository.py` 188행 update(), 199행 delete() | 해당 id 줄만 바꾸거나 빼고 다시 쓰기 |
| 안전한 교체 | `repository.py` 115행 rewrite(), 130행 | `os.replace`로 임시 파일과 원본을 한 번에 교체 |
| 월별 요약 | `services.py` 236~244행 | 거래를 한 건씩 받아 수입·지출 합계만 누적 |
| CSV 입출력 | `services.py` 265행 import_csv(), 312행 export_csv() | CSV 한 줄과 거래 한 건을 서로 변환 |

### 3-2. 계층별 책임 (모델 / 저장소 / 서비스 / CLI)

**한 줄 답:** 화면, 규칙, 파일, 데이터 모양을 따로 맡겨서 한 곳을 고쳐도 다른 곳이 흔들리지 않습니다.

**비유:** 안내 데스크는 창고 문을 직접 열지 않습니다. 접수한 내용을 검토팀에 넘기고, 창고 일은 창고가 합니다.

| 계층 | 맡은 일 | 맡지 않는 일 | 적용위치 |
|---|---|---|---|
| CLI | 입력받기, 결과 출력 | 계산, 파일 다루기 | `cli.py` 251행 cmd_summary() |
| 서비스 | 검증, 규칙, 계산 | 화면 출력 | `services.py` 230행 summarize_month() |
| 저장소 | 파일 읽기·쓰기 | 업무 규칙 판단 | `repository.py` 152행 iter_all() |
| 모델 | 데이터의 모양 | 파일, 화면 | `models.py` 25행 Transaction, 145행 MonthlySummary |

네 계층을 연결하는 곳은 `services.py` 79행 from_data_dir()입니다. 저장소들을 만들어 서비스에 넣어 줍니다.

### 3-3. yield 제너레이터로 스트리밍하는 이유

**한 줄 답:** `yield`는 한 건을 넘기고 멈췄다가 다음 요청이 오면 이어 가므로, 파일이 커도 메모리를 거의 쓰지 않습니다.

**비유:** 자재를 마당에 한꺼번에 쏟지 않고 컨베이어 벨트로 하나씩 받는 방식입니다.

| 순서 | 적용위치 | 그 줄이 하는 일 |
|---|---|---|
| ① 한 줄 읽기 | `repository.py` 70행 iter_records(), 86행 | 한 줄을 읽어 `yield`로 넘기고 멈춤 |
| ② 거래로 바꾸기 | `repository.py` 152행 iter_all(), 156행 | 받은 줄을 Transaction 한 건으로 바꿔 다시 넘김 |
| ③ 조건 거르기 | `services.py` 220행 iter_matching(), 222행 | 조건에 맞는 거래만 통과 (`search`, `export`에서 사용) |
| ④ 최신 N건 고르기 | `services.py` 50행 latest_first(), 58행 | `heapq.nlargest`로 N건만 들고 있기 |

거래 30만 건(40MB) 파일에서 최신 10건을 고를 때 메모리를 최대 0.06MB 썼습니다. 통째로 읽으면 약 190MB입니다.

### 3-4. 데코레이터로 공통 관심사 분리

**한 줄 답:** 오류 안내, 실행 로그, 시간 측정을 한 번만 만들고 `@` 한 줄로 명령에 붙여, 명령 함수에는 본래 할 일만 남겼습니다.

**비유:** 어떤 작업이든 똑같이 거치는 안전관리 절차입니다. 작업자마다 절차를 새로 만들지 않습니다.

| 데코레이터 | 하는 일 | 만든 곳 | 붙인 곳 |
|---|---|---|---|
| `@handle_errors` | 오류를 원인+힌트로 바꾸고 0이 아닌 종료 코드 반환 | `decorators.py` 35행 handle_errors() | `cli.py` 459행 (main 전체에 한 번) |
| `@log_execution` | 시작·완료·실패를 `data/app.log`에 기록 | `decorators.py` 68행 log_execution() | `cli.py` 194행 등 명령 함수마다 |
| `@measure_time` | 걸린 시간을 `data/app.log`에 기록 | `decorators.py` 85행 measure_time() | `cli.py` 195행 등 명령 함수마다 |

### 3-5. 타입 힌트로 입출력 계약 명확히 하기

**한 줄 답:** 무엇을 받고 무엇을 돌려주는지 코드에 적어 두어, 실행하기 전에 타입 검사를 켠 편집기가 실수를 잡아 줍니다.

**비유:** 자재 발주서의 규격란입니다. 규격이 적혀 있으면 잘못된 자재가 들어오기 전에 알 수 있습니다.

| 코드 예 | 적용위치 | 얻는 이점 |
|---|---|---|
| `Literal["income", "expense"]` | `models.py` 17행 | 두 값 말고 다른 글자를 쓰면 타입 검사를 켠 편집기가 표시 |
| `-> Iterator[Transaction]` | `repository.py` 152행 iter_all() | 목록이 아니라 한 건씩 나온다는 것을 타입만 보고 알 수 있음 |
| `-> Budget \| None` | `repository.py` 263행 get() | 예산이 없을 수 있으니 확인하라고 알려 줌 (`services.py` 253행에서 확인) |
| `-> int` | `cli.py` 460행 main() | 명령은 반드시 종료 코드를 돌려준다는 약속 |

## 4. 스크린샷

미션이 요구한 기능 10개를 실제로 실행한 화면 9장입니다. 화면마다 그 화면을 만든 코드 위치를 함께 적었습니다.

**첫 실행**: 저장 파일 3개와 기본 카테고리 5개를 자동으로 만들고 안내합니다.<br>적용위치: `services.py` 90행 initialize(), `cli.py` 185행 print_notes()

<img src="screenshots/02_first_run.png" alt="첫 실행" width="720">

**add 재입력**: 잘못된 날짜·타입·카테고리·금액은 원인과 힌트를 보여 주고 다시 묻습니다.<br>적용위치: `cli.py` 173행 ask(), 196행 cmd_add()

<img src="screenshots/04_add_retry.png" alt="add 재입력" width="720">

**list 최신순**: `--limit 5`로 최신 5건을 표로 보여 줍니다.<br>적용위치: `cli.py` 212행 cmd_list(), `formatter.py` 54행 format_transactions()

<img src="screenshots/05_list_latest.png" alt="list 최신순" width="720">

**search 검색**: 기간+카테고리, 메모+태그 조건을 모두 만족하는 거래만 나옵니다.<br>적용위치: `cli.py` 237행 cmd_search(), `models.py` 118행 matches()

<img src="screenshots/06_search_filter.png" alt="search 검색" width="720">

**budget과 summary**: 예산을 저장하면 요약에 총수입·총지출·잔액, 지출 TOP 3, 예산 사용률이 나오고, 예산을 넘으면 `[경고]`가 붙습니다.<br>적용위치: `cli.py` 280행 cmd_budget_set(), 251행 cmd_summary(), 266~267행

<img src="screenshots/08_summary_over_budget.png" alt="summary 예산 초과" width="720">

**category 관리**: 사용 중인 카테고리는 삭제를 막고, `--replace`를 주면 거래를 옮긴 뒤 삭제합니다. 마지막은 남은 목록입니다.<br>적용위치: `services.py` 129행 remove_category(), `cli.py` 308행 cmd_category_list()

<img src="screenshots/12_category_remove_blocked.png" alt="category 삭제" width="720">

**update 수정**: 바꿀 항목만 옵션으로 주고, 수정 전후를 나란히 보여 줍니다.<br>적용위치: `cli.py` 326행 cmd_update(), `services.py` 204~208행

<img src="screenshots/13_update_before_after.png" alt="update 수정" width="720">

**delete 삭제**: 삭제한 뒤 같은 id를 다시 지우면 "거래가 없습니다"라고 안내합니다.<br>적용위치: `cli.py` 341행 cmd_delete(), `repository.py` 180~183행

<img src="screenshots/14_delete.png" alt="delete 삭제" width="720">

**export와 import**: 기간 조건이 없으면 막고, 틀린 줄은 이유와 함께 건너뜁니다.<br>적용위치: `cli.py` 359행 cmd_export(), 349행 cmd_import(), `services.py` 299~301행

<img src="screenshots/15_export_import.png" alt="export와 import" width="720">

## 5. 요구사항 체크표

### 5-1. 기능 10개

| 요구사항 | 충족 | 적용위치 |
|---|---|---|
| add: 대화형 입력, 저장 성공 메시지와 id 출력 | ✅ | `cli.py` 196행 cmd_add(), 206행 |
| list: `--limit`(기본 10건), 최신순, 스트리밍 | ✅ | `cli.py` 78행, `services.py` 217행 list_transactions() |
| search: 기간, 카테고리, 타입, 메모, 태그 조건, 최신순 | ✅ | `cli.py` 82~88행, `models.py` 118행 matches() |
| summary: 총수입·총지출·잔액, `--top N`, "데이터 없음" | ✅ | `cli.py` 251행 cmd_summary(), 257행 |
| budget: 월 예산 저장, summary에 사용률과 초과 경고 | ✅ | `cli.py` 280행 cmd_budget_set(), 264~267행 |
| category: add/list/remove, 사용 중이면 막거나 대체 | ✅ | `services.py` 118행 add_category(), 129행 remove_category() |
| update: 옵션 방식으로 고정, 없는 id 안내 | ✅ | `services.py` 178행 update_transaction(), `repository.py` 180~183행 |
| delete: `--id`로 삭제, 없는 id 안내 | ✅ | `repository.py` 199행 delete(), 180~183행 |
| import: CSV 일괄 등록, 처리 건수 출력 | ✅ | `services.py` 265행 import_csv(), `cli.py` 351행 |
| export: 기간 조건 필수, 처리 건수 출력 | ✅ | `services.py` 312행 export_csv(), `cli.py` 360~364행, 373행 |

### 5-2. 저장, 구조, 오류 처리

| 요구사항 | 충족 | 적용위치 |
|---|---|---|
| 저장 파일 3개 이상, JSONL 한 가지 형식 | ✅ | `repository.py` 39~41행 |
| 기본 폴더 `./data`, `--data-dir`로 변경 | ✅ | `cli.py` 35행, 58행 |
| 첫 실행 때 파일과 기본 카테고리 자동 생성 | ✅ | `services.py` 90행 initialize() |
| dataclass 모델, 클래스 2개 이상 | ✅ | `models.py` 25행 Transaction, `services.py` 61행 BudgetService |
| 날짜·금액·타입·카테고리 검증 후 다시 묻기 | ✅ | `cli.py` 173행 ask(), `validators.py` 22행 parse_date(), 45행 parse_amount(), 56행 parse_type(), `services.py` 105행 require_category() |
| 제너레이터 스트리밍 | ✅ | `repository.py` 86행, 156행 |
| update/delete의 안전한 저장 (임시 파일 후 교체) | ✅ | `repository.py` 115행 rewrite(), 130행 |
| 데코레이터 1개 이상 (3개 적용) | ✅ | `decorators.py` 35행 handle_errors(), 68행 log_execution(), 85행 measure_time() |
| 오류는 원인+힌트, 스택트레이스 없음 | ✅ | `decorators.py` 45~63행, `cli.py` 48행 error() |
| 정상 종료 0, 오류 종료는 0이 아닌 값 | ✅ | `__main__.py` 12행, `errors.py` 17행 |
| 모든 명령 `--help`, 옵션 표기 통일 | ✅ | `cli.py` 54행 build_parser(), `tests/test_budget_app.py` 182행 test_every_command_has_help() |
| 모듈 3개 이상으로 분리 | ✅ | 2-1의 파일별 역할 |
| Python 3.10 이상, 표준 라이브러리만 사용 | ✅ | 각 파일 맨 위의 `import` 줄 (예: `repository.py` 28~33행) |
| README에 실행 방법, 저장 위치·형식, 명령 예시, CSV 스키마 | ✅ | 1-1, 2-2, 1-2, 2-3 |

### 5-3. 보너스 과제

| 요구사항 | 충족 | 적용위치 |
|---|---|---|
| 백업: 타임스탬프가 붙은 백업 생성 | ✅ | `repository.py` 292행 backup_data_dir() |
| 반복 내역: 규칙 등록, 특정 월에 자동 생성 | ✅ | `services.py` 335행 add_recurring(), 352행 apply_recurring() |
| 외부 라이브러리 없이 표 정렬 | ✅ | `formatter.py` 20행 display_width(), 36행 format_table() |
| 저장 원자성: 임시 파일에 쓰고 교체 | ✅ | `repository.py` 123행, 130행 |

## 6. 핵심 용어·명령어

### 6-1. 용어

| 용어 | 한 줄 뜻 | 비유 | 적용위치 |
|---|---|---|---|
| CLI | 글자로 명령을 입력해 쓰는 프로그램 화면 | 접수 창구 | `cli.py` 460행 main() |
| argparse | 명령과 옵션을 해석하는 표준 모듈 | 접수증 양식 | `cli.py` 54행 build_parser() |
| JSONL | 한 줄에 JSON 1건씩 적는 텍스트 형식 | 한 줄에 한 건 적는 작업일지 | `repository.py` 108행 |
| CRUD | 생성·조회·수정·삭제, 네 가지 기본 작업 | 입고·재고 확인·교체·반출 | `repository.py` 169행 add(), 175행 get(), 188행 update(), 199행 delete() |
| 원자적 교체 | 전부 바뀌거나 전혀 안 바뀌게 한 번에 바꾸기 | 새 배관을 다 만든 뒤 한 번에 교체 | `repository.py` 130행 |
| 계층(Layer) | 역할별로 나눈 코드 묶음 | 층마다 다른 부서 | 3-2 참고 |
| dataclass | 필드만 적으면 기본 기능을 만들어 주는 클래스 | 규격이 정해진 부재 카드 | `models.py` 24행 |
| 제너레이터 / `yield` | 값을 하나씩 넘기고 멈추는 함수 / 그때 쓰는 키워드 | 컨베이어 벨트 | `repository.py` 86행, 156행 |
| `heapq.nlargest` | 큰 값 N개만 들고 있으면서 고르기 | N칸짜리 선반 | `services.py` 58행 |
| 데코레이터 | 함수를 감싸 공통 기능을 덧붙이는 함수 | 공통 안전관리 절차 | `decorators.py` 35행 handle_errors() |
| `functools.wraps` | 감싼 뒤에도 원래 함수 이름을 유지 | 포장해도 남겨 두는 품명표 | `decorators.py` 41행 |
| 타입 힌트 / `Literal` | 값의 종류를 적은 표시 / 허용 값을 정해 두는 타입 | 발주서 규격란 | `models.py` 17행 |
| 예외 / 스택트레이스 | 실행 중 문제 신호 / 오류가 난 경로 기록 | 경보 / 사고 경위서 | `errors.py` 13행 AppError, `decorators.py` 59행 |
| 종료 코드 | 프로그램이 끝날 때 남기는 숫자 (0은 정상) | 작업 완료 도장 | `__main__.py` 12행 |

### 6-2. 명령어

가계부 명령 10개는 1-2에 있습니다.

| 명령어 | 한 줄 뜻 | 적용위치 |
|---|---|---|
| `python -m budget_app` | 폴더(패키지)를 프로그램으로 실행 | `__main__.py` 12행 |
| `--help` | 사용법 보기 | `cli.py` 54행 build_parser() |
| `--data-dir 폴더` | 저장 폴더 바꾸기 | `cli.py` 58행 |
| `python -m unittest discover -s tests -v` | 자동 테스트 실행 | `tests/test_budget_app.py` 26행 CliTestCase |
| `echo $?` (맥) / `echo %errorlevel%` (윈도우 명령 프롬프트) | 직전 명령의 종료 코드 확인 | `__main__.py` 12행이 남긴 값 |
