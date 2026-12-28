"""전후 그래프와 구현 사례 층을 output/에 HTML로 그린다.

근거: docs/02-architecture.md 폴더 구조

이력
2026-12-28  eple  처음 작성
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from repo_graph.commands import visualize  # noqa: E402

if __name__ == "__main__":
    sys.exit(visualize())
