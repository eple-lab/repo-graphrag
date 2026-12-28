"""검색과 둘러보기 서버를 확인한다. 이상한 입력도 넣어 본다.

이력
2026-12-28  eple  처음 작성 — 검색과 서버 테스트
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from repo_graph.graph.search import search
from repo_graph.graph.store import load_graph
from repo_graph.web.server import STATIC, create_app

DATA = Path(__file__).parents[1] / "data" / "triples.json"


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
    assert len(data["nodes"]) == 123 and len(data["edges"]) == 133


def test_search_api_limits(client):
    assert client.get("/api/search", params={"q": "네온"}).json()[0]["name"] == "Neon"
    assert client.get("/api/search").json() == []
    assert client.get("/api/search", params={"q": "a" * 101}).status_code == 422
    assert client.get("/static/../server.py").status_code == 404
    assert client.get("/docs").status_code == 404


def test_screen_never_builds_html_from_text():
    source = (STATIC / "app.js").read_text("utf-8")
    assert not any(word in source for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("))
