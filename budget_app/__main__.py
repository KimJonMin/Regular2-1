"""`python -m budget_app` 으로 실행했을 때 가장 먼저 실행되는 파일.

비유: 건물의 '정문'. 들어오면 바로 안내 데스크(cli.main)로 보낸다.
main()이 돌려준 숫자를 sys.exit()에 넘겨서 운영체제에 종료 코드(0=정상, 그 외=오류)를 알린다.
"""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
