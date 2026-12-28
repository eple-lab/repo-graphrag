"""둘러보기 화면과 검색을 내보내는 서버.

하는 일
1. v1 그래프(상세 층 포함)를 켤 때 한 번 읽어 화면에 준다.
2. 검색어를 받아 노드를 찾는다. 긴 검색어는 거절한다.
3. 바깥 스크립트와 다른 사이트의 틀 안에 넣기를 막는 머리글을 붙인다. LLM과 키를 다루지 않는다.

근거: docs/decisions/0011-two-screens.md, docs/01-prd.md 보안

이력
2026-12-28  eple  처음 작성 — 둘러보기와 검색
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from repo_graph.graph.search import MAX_QUERY, search
from repo_graph.graph.store import load_graph

STATIC = Path(__file__).parent / "static"
DATA = Path(__file__).parents[3] / "data" / "triples.json"
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
                               "form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def create_app(data: Path = DATA) -> FastAPI:
    """서버를 만든다. 그래프 데이터가 틀리면 켜지지 않는다."""
    graph = load_graph(data, "v1", detail=True)
    keep = ("url", "main_language", "uses_agent", "uses_3d", "absent", "summary", "limit", "first_choice", "kind", "aliases")
    payload = {
        "nodes": [{"type": kind, "name": name, **{k: d[k] for k in keep if k in d}}
                  for (kind, name), d in graph.nodes(data=True)],
        "edges": [{"h": list(h), "r": r, "t": list(t), "path": d["source"]["path"]}
                  for h, t, r, d in graph.edges(keys=True, data=True)],
    }
    app = FastAPI(title="프로젝트 그래프", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def add_headers(request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith("/check"):
            response.headers.update(HEADERS)
        return response

    @app.get("/")
    def home() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/api/graph")
    def whole_graph() -> JSONResponse:
        return JSONResponse(payload)

    @app.get("/api/search")
    def find(q: str = Query(default="", max_length=MAX_QUERY)) -> list[dict]:
        return search(graph, q)

    @app.get("/healthz")
    def health() -> dict:
        return {"ok": True}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
