"""검색과 둘러보기 서버를 확인한다. 이상한 입력도 넣어 본다.

이력
2026-12-28  eple  처음 작성 — 검색과 서버 테스트
2026-12-28  eple  새 질문, 키 숨기기, 횟수 제한 테스트 추가
2026-12-28  eple  그래프 화면과 데이터 테스트 추가
2026-12-29  eple  준비된 질문, 로고 테스트 추가
"""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from repo_graph.graph.search import search
from repo_graph.graph.store import load_graph
from repo_graph.llm.base import LLMAuthError
from repo_graph.web.server import PER_VISITOR, STATIC, RateLimit, create_app

DATA = Path(__file__).parent / "fixtures" / "four-repos" / "triples.json"


@pytest.fixture(scope="module")
def graph():
    return load_graph(DATA, "v1", detail=True)


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(DATA))


@pytest.mark.parametrize("text,kind,name", [
    ("인젝션 방어", "Feature", "프롬프트 인젝션 방어"), ("인젝션방어", "Feature", "프롬프트 인젝션 방어"),
    ("네온", "Service", "Neon"), ("랭그래프", "Tech", "LangGraph"), ("LANGGRAPH", "Tech", "LangGraph"),
    ("react-dom", "Tech", "React"), ("숲속여행", "Repo", "healing-forest-trip"),
    ("프롬프트 인젝션은 어디를 참고해?", "Feature", "프롬프트 인젝션 방어"), ("혼동 행렬", "Feature", "분류 성능 평가"),
    ("injection.py", "File", "cue-route/src/cue_route/injection.py")])
def test_first_result(graph, text, kind, name):
    assert search(graph, text)[0] == {"type": kind, "name": name}


@pytest.mark.parametrize("text", ["", "   ", "없는말없는말", "<script>", "%00", "'; DROP", "가" * 5000])
def test_strange_queries_return_nothing(graph, text):
    assert search(graph, text) == []


def test_repo_name_does_not_list_every_file(graph):
    assert [r["type"] for r in search(graph, "cue-route")] == ["Repo"]


def test_pages_and_headers(client):
    home = client.get("/")
    assert home.status_code == 200 and "프로젝트 그래프" in home.text
    assert "default-src 'self'" in home.headers["content-security-policy"]
    data = client.get("/api/graph").json()
    assert len(data["nodes"]) == 132 and len(data["edges"]) == 150


def test_search_api_limits(client):
    assert client.get("/api/search", params={"q": "네온"}).json()[0]["name"] == "Neon"
    assert client.get("/api/search").json() == []
    assert client.get("/api/search", params={"q": "a" * 101}).status_code == 422
    assert client.get("/static/../server.py").status_code == 404
    assert client.get("/docs").status_code == 404


def test_screen_never_builds_html_from_text():
    source = "".join((STATIC / name).read_text("utf-8") for name in ("app.js", "ask.js", "graph.js", "graph-page.js"))
    assert "localStorage" not in source and "sessionStorage" not in source
    assert not any(word in source for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("))


@pytest.mark.parametrize("path", ["/graph", "/graph/v0", "/graph/cue-route"])
def test_graph_pages_keep_the_strict_policy(client, path):
    page = client.get(path)
    policy = page.headers["content-security-policy"]
    assert page.status_code == 200 and "default-src 'self'" in policy and "unsafe" not in policy
    assert not re.search(r"<style|style=|<script(?![^>]*\bsrc=)|https?://", page.text)
    for asset in re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text):
        assert client.get(asset).status_code == 200


@pytest.mark.parametrize("path", ["/graph/없는저장소", "/graph/..%5Cserver.py", "/graph/%3Cscript%3E", "/api/viz/repo/없음",
                                  "/api/viz/v2", "/graph/a/b"])
def test_unknown_graph_is_not_found(client, path):
    res = client.get(path)
    assert res.status_code == 404 and "server.py" not in res.text and "<script>" not in res.text.replace('<script src', '')


def test_graph_data(client):
    v1 = client.get("/api/viz/v1").json()
    assert len(v1["nodes"]) == 51 and len(v1["edges"]) == 63 and v1["single"] is True
    assert [k for k, on in v1["toggles"].items() if on] == ["Tech", "Architecture", "Domain", "Service", "Database"]
    assert v1["cards"]["Repo:cue-route"]["href"] == "/graph/cue-route"
    v0 = client.get("/api/viz/v0").json()
    assert len(v0["nodes"]) == 33 and len(v0["edges"]) == 43
    detail = client.get("/api/viz/repo/cue-route").json()
    assert detail["repo"] == "cue-route" and "cue-route" in detail["projects"]
    assert [n["id"] for n in detail["nodes"] if n["kind"] == "Repo"] == ["Repo:cue-route"]


SECRET = "secret-visitor-key-1234567890"
PLAN = {"goal": "repos", "conditions": [{"relation": "USES_TECH", "value": "React", "exclude": False}],
        "flags": [{"field": "uses_3d", "value": "true", "exclude": True}]}


class FakeLLM:
    model = "fake"

    def __init__(self, replies):
        self.replies = list(replies)

    def complete(self, system, user, schema):
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply, {"input": 1, "output": 1}


def asking(*replies):
    keys = []
    return TestClient(create_app(DATA, lambda provider, key: keys.append((provider, key)) or FakeLLM(replies))), keys


def test_new_question_uses_the_visitor_key():
    client, keys = asking(PLAN, {"answer": "cue-route입니다.", "names": ["cue-route"]})
    res = client.post("/api/ask", json={"question": "React만 쓰는 곳은?", "key": f" {SECRET} "})
    body = res.json()
    assert res.status_code == 200 and body["names"] == ["cue-route"] and body["calls"] == 2
    assert body["facts"][0]["url"].startswith("https://github.com/eple-lab/cue-route/blob/")
    assert keys == [("gemini", SECRET)] and SECRET not in res.text and res.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("reply,status", [(LLMAuthError(SECRET), 401), (RuntimeError(SECRET), 500)])
def test_errors_never_show_the_key(reply, status, caplog):
    res = asking(reply)[0].post("/api/ask", json={"question": "질문", "key": SECRET})
    assert res.status_code == status and SECRET not in res.text and SECRET not in caplog.text


@pytest.mark.parametrize("body", [{}, {"question": "질문"}, {"question": "", "key": SECRET}, {"question": "가" * 301, "key": SECRET},
                                  {"question": "질문", "key": SECRET * 20}, {"question": ["x"], "key": SECRET}])
def test_bad_requests_do_not_echo_the_key(body):
    res = asking()[0].post("/api/ask", json=body)
    assert res.status_code == 422 and SECRET not in res.text


def test_too_many_questions():
    client, _ = asking(*[{"goal": "unknown"}] * 20)
    codes = [client.post("/api/ask", json={"question": "질문", "key": SECRET}).status_code for _ in range(PER_VISITOR + 1)]
    assert codes == [200] * PER_VISITOR + [429]


def test_limit_opens_again_after_a_minute():
    now = [0.0]
    limit = RateLimit(lambda: now[0])
    assert all(limit.allow("a") for _ in range(PER_VISITOR)) and not limit.allow("a") and limit.allow("b")
    now[0] = 61
    assert limit.allow("a")


def test_provider_is_chosen_from_the_list():
    client, keys = asking({"goal": "unknown"})
    assert client.post("/api/ask", json={"question": "질문", "key": SECRET, "provider": "openai"}).status_code == 200
    assert client.post("/api/ask", json={"question": "질문", "key": SECRET, "provider": "opencode"}).status_code == 422
    assert keys == [("openai", SECRET)]


def test_every_relation_and_kind_has_a_korean_name():
    from repo_graph.domain.schema import DETAIL, V1

    ask_js, app_js = ((STATIC / name).read_text("utf-8") for name in ("ask.js", "app.js"))
    for relation, (_, kind) in (V1 | DETAIL).items():
        assert f"{relation}:" in ask_js and f"{kind}:" in app_js


ROOT = Path(__file__).parents[1]


def test_ready_answers_need_no_key_and_no_model():
    calls = []
    client = TestClient(create_app(ROOT / "data" / "triples.json", lambda *a: calls.append(a)))
    listed = client.get("/api/ready").json()
    checks = {c["id"]: c["question"] for c in json.loads((ROOT / "data" / "checks.json").read_text("utf-8"))}
    assert {i["id"]: i["question"] for i in listed["items"]} == checks and listed["stale"] is False
    for item in listed["items"]:
        body = client.get(f"/api/ready/{item['id']}").json()
        assert body["question"] == item["question"] and body["answer"] and body["saved"].startswith("20")
        assert all(f["url"] is None or f["url"].startswith("https://github.com/eple-lab/") for f in body["facts"] + body["rejected"])
    assert client.get("/api/ready/C-14").json()["facts"][0]["exact"] and calls == []


@pytest.mark.parametrize("name", ["없음", "..%2Fserver.py", "C-01%00", "x" * 500])
def test_unknown_ready_question(client, name):
    assert client.get(f"/api/ready/{name}").status_code == 404


@pytest.mark.parametrize("text", [None, "{", "[]", '{"rows": [{"id": "C-01", "graph": "v1"}]}', '{"model": "m", "started": "x", "rows": "?"}'])
def test_broken_results_leave_the_site_open(tmp_path, monkeypatch, text):
    monkeypatch.setenv("CHECK_SCREEN", "0")
    path = tmp_path / "results.json"
    if text is not None:
        path.write_text(text, "utf-8")
    client = TestClient(create_app(DATA, results=path))
    assert client.get("/api/ready").json() == {"items": []} and client.get("/").status_code == 200


def test_old_answers_are_marked(client):
    assert client.get("/api/ready").json()["stale"] is True  # 다른 데이터로 잰 답이다


@pytest.mark.parametrize("path", ["/", "/graph"])
def test_title_leads_home_with_a_logo(client, path):
    page = client.get(path).text
    assert re.search(r'<h1><a id="home" href="/"><img src="/static/logo.svg"', page)
    logo = client.get("/static/logo.svg")
    assert logo.headers["content-type"].startswith("image/svg+xml") and "<script" not in logo.text
