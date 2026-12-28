"""데모 서버를 켠다. 기본은 이 PC에서만 열리는 http://127.0.0.1:8000 이다.

하는 일
1. PORT가 있으면(배포 환경) 그 번호로 모든 주소에서 받는다. 없으면 이 PC에서만 받는다.

근거: docs/02-architecture.md 폴더 구조, docs/decisions/0011-two-screens.md

이력
2026-12-28  eple  처음 작성
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import uvicorn  # noqa: E402

from repo_graph.web.server import create_app  # noqa: E402

if __name__ == "__main__":
    port = os.environ.get("PORT")
    uvicorn.run(create_app(), host="0.0.0.0" if port else "127.0.0.1", port=int(port or 8000), server_header=False)
