"""둘러보기 화면과 검색을 내보내는 서버.

하는 일
1. v1 그래프(상세 층 포함)를 켤 때 한 번 읽어 화면에 준다.
2. 검색어를 받아 노드를 찾는다. 긴 검색어는 거절한다.
3. 새 질문은 방문자가 보낸 키로만 답한다. 키는 요청을 처리하는 동안만 쓰고 저장하거나 기록하지 않는다.
4. 새 질문의 횟수를 방문자별, 전체로 제한한다.
5. 바깥 스크립트와 다른 사이트의 틀 안에 넣기를 막는 머리글을 붙인다.
6. 결과 확인 화면(/check)을 붙인다. CHECK_SCREEN=0이면 붙이지 않고 gradio도 불러오지 않는다.

근거: docs/decisions/0006-deploy-demo.md, 0011-two-screens.md, docs/01-prd.md 보안

이력
2026-12-28  eple  처음 작성 — 둘러보기와 검색
2026-12-28  eple  방문자 키로 새 질문 받기 추가
2026-12-28  eple  Gemini와 OpenAI 가운데 고르기 추가
2026-12-28  eple  결과 확인 화면 붙이기와 끄는 설정 추가
"""

from __future__ import annotations

import logging
import os
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

from repo_graph.graph.search import MAX_QUERY, search
from repo_graph.agent.flow import MAX_QUESTION, ask
from repo_graph.graph.store import load_graph
from repo_graph.llm.base import LLMAuthError, LLMBusyError, LLMClient, LLMError
from repo_graph.llm.factory import PROVIDERS, make_client

STATIC = Path(__file__).parent / "static"
DATA = Path(__file__).parents[3] / "data" / "triples.json"
RESULTS = Path(__file__).parents[3] / "output" / "evaluation" / "results.json"
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
                               "form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
# 결과 확인 화면은 Gradio가 인라인 스크립트를 쓰므로 CSP는 빼고 나머지만 붙인다
CHECK_HEADERS = {name: value for name, value in HEADERS.items() if name != "Content-Security-Policy"}

PER_VISITOR, PER_SERVER, WINDOW = 6, 30, 60.0  # 60초 동안의 새 질문 수
log = logging.getLogger("repo_graph.web")


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION)
    key: SecretStr = Field(min_length=1, max_length=200)
    provider: str = Field(default="gemini", max_length=20)


class RateLimit:
    """최근 60초의 질문 수를 센다. 서버가 하나일 때만 맞고, 다시 켜면 처음부터 센다."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock, self._all, self._by, self._lock = clock, deque(), {}, Lock()

    def allow(self, visitor: str) -> bool:
        with self._lock:
            now = self._clock()
            for name in list(self._by):
                self._drop(self._by[name], now)
                if not self._by[name]:
                    del self._by[name]
            self._drop(self._all, now)
            mine = self._by.setdefault(visitor, deque())
            if len(mine) >= PER_VISITOR or len(self._all) >= PER_SERVER:
                return False
            mine.append(now)
            self._all.append(now)
            return True

    @staticmethod
    def _drop(times: deque, now: float) -> None:
        while times and now - times[0] > WINDOW:
            times.popleft()


def create_app(data: Path = DATA, make_llm: Callable[[str, str], LLMClient] = make_client,
               results: Path = RESULTS) -> FastAPI:
    """서버를 만든다. 그래프 데이터가 틀리면 켜지지 않는다."""
    graph = load_graph(data, "v1", detail=True)
    check_screen = os.environ.get("CHECK_SCREEN", "1") != "0"
    keep = ("url", "main_language", "uses_agent", "uses_3d", "absent", "summary", "limit", "first_choice", "kind", "aliases")
    payload = {
        "nodes": [{"type": kind, "name": name, **{k: d[k] for k in keep if k in d}}
                  for (kind, name), d in graph.nodes(data=True)],
        "edges": [{"h": list(h), "r": r, "t": list(t), "path": d["source"]["path"]}
                  for h, t, r, d in graph.edges(keys=True, data=True)],
        "check": check_screen,
    }
    app = FastAPI(title="프로젝트 그래프", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def add_headers(request, call_next):
        response = await call_next(request)
        path = request.url.path
        response.headers.update(CHECK_HEADERS if path == "/check" or path.startswith("/check/") else HEADERS)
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

    limit = RateLimit()
    links = {(kind, name): d.get("url") for (kind, name), d in graph.nodes(data=True)}

    def say(status: int, message: str) -> JSONResponse:
        return JSONResponse({"message": message}, status, headers={"Cache-Control": "no-store"})

    @app.exception_handler(RequestValidationError)
    def bad_request(request: Request, err: RequestValidationError) -> JSONResponse:
        # 기본 응답은 받은 값을 되돌려 준다. 키가 섞이지 않게 문구만 보낸다
        return say(422, f"질문은 {MAX_QUESTION}자까지, 키는 200자까지 쓸 수 있어요.")

    @app.post("/api/ask")
    def new_question(body: Ask, request: Request) -> JSONResponse:
        if body.provider not in PROVIDERS:
            return say(422, "고를 수 없는 모델이에요.")
        if not limit.allow(request.client.host if request.client else "?"):
            return say(429, "질문이 많아 잠시 쉬고 있어요. 1분 뒤 다시 해 주세요.")
        try:
            state = ask(graph, make_llm(body.provider, body.key.get_secret_value().strip()), body.question)
        except LLMError as err:
            return say({LLMAuthError: 401, LLMBusyError: 503}.get(type(err), 502), err.message)
        except ValueError as err:
            return say(422, str(err))
        except Exception as err:  # noqa: BLE001 - 내부 사정은 화면에 내보내지 않는다
            log.error("새 질문 실패: %s", type(err).__name__)
            return say(500, "답을 만들지 못했어요. 잠시 뒤 다시 해 주세요.")
        repos = {n: d for (k, n), d in links.items() if k == "Repo"}

        def show(fact: dict) -> dict:
            source = fact["source"]
            url = f"{repos[source['repo']]}/blob/{source['sha']}/{source['path']}" if source and "." in source["path"] else None
            return {"h": fact["h"], "r": fact["r"], "t": fact["t"], "path": source and source["path"], "url": url}

        found = state["found"]
        return JSONResponse({
            "answer": state["answer"], "names": state["names"], "facts": [show(f) for f in found["facts"]],
            "rejected": [show(f) for f in found["rejected"]], "paths": found["paths"], "unknown": found["unknown"],
            "unsupported": state["plan"]["unsupported"], "failure_stage": state["failure_stage"],
            "calls": state["calls"], "tokens": state["tokens"],
        }, headers={"Cache-Control": "no-store"})

    @app.get("/healthz")
    def health() -> dict:
        return {"ok": True}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    if check_screen:
        from repo_graph.web.check import mount

        app = mount(app, data, results)
    return app
