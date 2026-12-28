"""둘러보기 화면과 검색을 내보내는 서버.

하는 일
1. v1 그래프(상세 층 포함)를 켤 때 한 번 읽어 화면에 준다.
2. 검색어를 받아 노드를 찾는다. 긴 검색어는 거절한다.
3. 새 질문은 방문자가 보낸 키로만 답한다. 키는 요청을 처리하는 동안만 쓰고 저장하거나 기록하지 않는다.
4. 새 질문의 횟수를 방문자별, 전체로 제한한다.
5. 바깥 스크립트와 다른 사이트의 틀 안에 넣기를 막는 머리글을 붙인다.
6. 결과 확인 화면(/check)을 붙인다. CHECK_SCREEN=0이면 붙이지 않고 gradio도 불러오지 않는다.
7. 그래프 화면(/graph, /graph/v0, /graph/<저장소>)과 그 데이터를 준다. 그래프에 있는 저장소만 연다.
8. 준비된 질문은 평가 때 저장한 답을 키 없이 준다. 모델을 부르지 않는다.
9. 큰 요청은 앱이 읽기 전에 끊는다(web/limit.py).

근거: docs/decisions/0006-deploy-demo.md, 0011-two-screens.md, 0013-all-public-repos.md, docs/01-prd.md 보안

이력
2026-12-28  eple  처음 작성 — 둘러보기와 검색
2026-12-28  eple  방문자 키로 새 질문 받기 추가
2026-12-28  eple  Gemini와 OpenAI 가운데 고르기 추가
2026-12-28  eple  결과 확인 화면 붙이기와 끄는 설정 추가
2026-12-28  eple  그래프 화면, 경량 에이전트와 팀 프로젝트 표시 추가
2026-12-28  eple  문서 종류와 저장소 생성일 추가
2026-12-29  eple  AI 모델 추가
2026-12-29  eple  준비된 질문의 저장된 답 추가
2026-12-29  eple  큰 요청을 읽기 전에 끊음
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from threading import Lock
from urllib.parse import quote

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

from repo_graph.graph.search import MAX_QUERY, search
from repo_graph.agent.flow import MAX_QUESTION, ask
from repo_graph.domain.schema import DETAIL
from repo_graph.evaluation.runner import fingerprint
from repo_graph.graph.store import load_graph, neighborhood
from repo_graph.llm.base import LLMAuthError, LLMBusyError, LLMClient, LLMError
from repo_graph.llm.factory import PROVIDERS, make_client
from repo_graph.viz.render import cards, graph_data
from repo_graph.web.limit import BodyLimit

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

# 그래프 화면의 켜고 끄기와 처음 상태. 언어, 보조 도구, 배포, 문서는 여러 곳을 한꺼번에 이어 가리기 쉬워 끈다.
# 도메인은 끄면 선 없이 떠 있는 프로젝트가 생겨 켠다
V1_TOGGLES = {"Tech": True, "Model": True, "Architecture": True, "Domain": True, "Service": True, "Metric": False,
              "Deployment": False, "Database": True, "Language": False, "Helper": False, "DocKind": False}
V0_TOGGLES = {"Language": True, "Library": True}
DETAIL_LIMIT = 200  # 한 프로젝트의 구현 사례와 파일이 다 들어가는 수


def more_link(kind: str, name: str) -> str | None:
    """안내 칸에서 더 볼 곳. 프로젝트는 상세 그래프, 문서 종류는 둘러보기의 파일 목록이다."""
    if kind == "Repo":
        return f"/graph/{name}"
    return f"/#{quote(f'{kind}:{name}')}" if kind == "DocKind" else None


def graph_views(data: Path, full, check: bool) -> dict:
    """그래프 화면 셋의 데이터를 만든다. 열쇠는 v1, v0, 저장소 이름이다."""
    v1, v0 = load_graph(data, "v1"), load_graph(data, "v0")
    repos = sorted(name for kind, name in full if kind == "Repo")

    def page(title: str, graph, **options) -> dict:
        return {"title": title, "check": check, **graph_data(graph, **options)}

    views = {
        "v1": page("바꾼 후 (v1): 무엇을 어떤 구조로 만들었나", v1, toggles=V1_TOGGLES, single=True,
                   cards=cards(v1, more_link)),
        "v0": page("바꾸기 전 (v0): 무엇을 쓰나", v0, toggles=V0_TOGGLES, single=True, cards=cards(v0)),
    }
    detail = full.edge_subgraph([e for e in full.edges(keys=True) if e[2] in DETAIL]).copy()
    for repo in repos:
        key = ("Repo", repo)
        detail.add_node(key)  # 구현 사례가 없어도 화면은 만든다
        near = neighborhood(detail, key, 2, DETAIL_LIMIT)
        team = " · 팀 프로젝트" if full.nodes[key].get("team") else ""
        note = "" if near.number_of_edges() else "아직 정리한 구현 사례가 없습니다."
        views[f"repo/{repo}"] = {**page(f"구현 사례 층: {repo}{team}", near, note=note, spring=170),
                                 "repo": repo, "projects": repos}
    return views


# 준비된 질문에서 먼저 보일 것. 여러 단계, 제외 조건, 모델, 문서처럼 서로 다른 종류를 앞에 둔다
READY_FIRST = ["C-04", "C-10", "C-14", "C-15", "C-16", "C-11"]


def load_ready(results: Path, data: Path) -> dict:
    """평가 때 저장한 v1의 답. 파일이 없거나 깨졌으면 비우고, 서버는 그대로 켠다."""
    try:
        saved = json.loads(results.read_text("utf-8"))
        rows = {r["id"]: r for r in saved["rows"] if r["graph"] == "v1"}
        for row in rows.values():
            present({}, row)  # 화면에 넘길 수 있는 모양인지 켤 때 확인한다
            if not isinstance(row["question"], str):
                raise TypeError
        info = {"model": str(saved["model"]), "saved": str(saved["started"])[:10],
                "stale": saved.get("fingerprint") != fingerprint(str(saved["model"]), data.parent)}
    except FileNotFoundError:
        return {"info": {}, "rows": {}}
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        log.error("저장된 답을 읽지 못함: %s", type(err).__name__)
        return {"info": {}, "rows": {}}
    order = [i for i in READY_FIRST if i in rows] + [i for i in rows if i not in READY_FIRST]
    return {"info": info, "rows": {i: rows[i] for i in order}}


def present(repos: dict[str, str], state: dict) -> dict:
    """에이전트의 결과를 화면에 넘길 모양으로 바꾼다. repos는 {저장소: 주소}다."""
    def show(fact: dict) -> dict:
        source = fact["source"]
        home = repos.get(source["repo"]) if source else None
        url = f"{home}/blob/{source['sha']}/{source['path']}" if home and "." in source["path"] else None
        return {"h": fact["h"], "r": fact["r"], "t": fact["t"], "path": source and source["path"], "url": url,
                "exact": fact.get("exact", [])}

    found = state["found"]
    return {
        "answer": state["answer"], "names": state["names"], "facts": [show(f) for f in found["facts"]],
        "rejected": [show(f) for f in found["rejected"]], "paths": found["paths"], "unknown": found["unknown"],
        "unsupported": state["plan"]["unsupported"], "failure_stage": state["failure_stage"],
        "calls": state["calls"], "tokens": state["tokens"],
    }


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
    keep = ("url", "sha", "main_language", "uses_agent", "light_agent", "uses_3d", "team", "absent", "summary", "limit", "first_choice", "kind", "aliases", "created", "other_docs")
    payload = {
        "nodes": [{"type": kind, "name": name, **{k: d[k] for k in keep if k in d}}
                  for (kind, name), d in graph.nodes(data=True)],
        "edges": [{"h": list(h), "r": r, "t": list(t), "path": d["source"]["path"],
                   **({"files": d["files"]} if d["files"] else {}), **({"names": d["packages"]} if r == "USES_MODEL" else {})}
                  for h, t, r, d in graph.edges(keys=True, data=True)],
        "check": check_screen,
    }
    views = graph_views(data, graph, check_screen)
    app = FastAPI(title="프로젝트 그래프", docs_url=None, redoc_url=None, openapi_url=None)

    app.add_middleware(BodyLimit)  # 먼저 넣어야 거절한 응답에도 아래의 머리글이 붙는다

    @app.middleware("http")
    async def add_headers(request, call_next):
        response = await call_next(request)
        path = request.url.path
        response.headers.update(CHECK_HEADERS if path == "/check" or path.startswith("/check/") else HEADERS)
        return response

    @app.get("/")
    def home() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    def graph_page(status: int = 200) -> FileResponse:
        return FileResponse(STATIC / "graph.html", status, headers={"Cache-Control": "no-cache"})

    @app.get("/graph")
    def graph_home() -> FileResponse:
        return graph_page()

    @app.get("/graph/{name}")
    def graph_of(name: str) -> FileResponse:
        return graph_page(200 if name == "v0" or f"repo/{name}" in views else 404)

    def graph_view(key: str) -> JSONResponse:
        if key not in views:
            return JSONResponse({"message": "그런 프로젝트가 없어요."}, 404)
        return JSONResponse(views[key])

    @app.get("/api/viz/repo/{name}")
    def repo_view(name: str) -> JSONResponse:
        return graph_view(f"repo/{name}")

    @app.get("/api/viz/{version}")
    def version_view(version: str) -> JSONResponse:
        return graph_view(version if version in {"v0", "v1"} else "")

    @app.get("/api/graph")
    def whole_graph() -> JSONResponse:
        return JSONResponse(payload)

    @app.get("/api/search")
    def find(q: str = Query(default="", max_length=MAX_QUERY)) -> list[dict]:
        return search(graph, q)

    limit = RateLimit()
    homes = {name: d.get("url") for (kind, name), d in graph.nodes(data=True) if kind == "Repo"}
    ready = load_ready(results, data)

    @app.get("/api/ready")
    def ready_questions() -> dict:
        return {**ready["info"], "items": [{"id": i, "question": r["question"]} for i, r in ready["rows"].items()]}

    @app.get("/api/ready/{name}")
    def ready_answer(name: str) -> JSONResponse:
        row = ready["rows"].get(name)
        if row is None:
            return JSONResponse({"message": "준비된 질문이 아니에요."}, 404)
        return JSONResponse({"question": row["question"], **ready["info"], **present(homes, row)})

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
        return JSONResponse(present(homes, state), headers={"Cache-Control": "no-store"})

    @app.get("/healthz")
    def health() -> dict:
        return {"ok": True}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    if check_screen:
        from repo_graph.web.check import mount

        app = mount(app, data, results)
    return app
