"""나만의 용돈 기입장 (budget_app) 패키지.

계층 구조
    __main__.py  → 실행 입구
    cli.py       → 명령 해석·대화형 입력·출력      (안내 데스크)
    services.py  → 업무 규칙·계산                 (설계 검토팀)
    repository.py→ 파일 읽기/쓰기(JSONL)          (자재 창고)
    models.py    → 데이터 구조(dataclass)          (부재 일람표)
    + decorators.py / validators.py / formatter.py / errors.py (공통 도구)
"""

__version__ = "1.0.0"
