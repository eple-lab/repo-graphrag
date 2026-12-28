"""v0·v1 그래프의 스키마를 검사하고 개수 비교 표를 저장한다.

근거: docs/02-architecture.md 폴더 구조

이력
2026-12-28  eple  처음 작성
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from repo_graph.commands import build  # noqa: E402

if __name__ == "__main__":
    sys.exit(build())
