"""공개 저장소 23개로 늘린 실제 데이터가 온전한지 확인한다.

근거: docs/decisions/0013-all-public-repos.md

이력
2026-12-28  eple  처음 작성 — 23개 데이터 테스트
"""

import json
from pathlib import Path

import networkx as nx

from repo_graph.agent.plan import Plan
from repo_graph.graph.query import run_plan
from repo_graph.graph.search import search
from repo_graph.graph.store import load_graph

DATA = Path(__file__).parents[1] / "data"
V0, V1 = load_graph(DATA / "triples.json", "v0"), load_graph(DATA / "triples.json", "v1", detail=True)
REPOS = {n for k, n in V1 if k == "Repo"}


def test_sizes():
    assert len(REPOS) == 23 and (V0.number_of_nodes(), V0.number_of_edges()) == (77, 146)
    base = load_graph(DATA / "triples.json", "v1")
    assert (base.number_of_nodes(), base.number_of_edges()) == (122, 255)
    assert (V1.number_of_nodes(), V1.number_of_edges()) == (122 + 315, 255 + 396)


def test_snapshots_match_the_allow_list_and_hold_no_text():
    allow = {r["name"]: r["sha"] for r in json.loads((DATA / "repos.json").read_text("utf-8"))["repos"]}
    snaps = [json.loads(p.read_text("utf-8")) for p in (DATA / "snapshot").glob("*.json")]
    assert {s["repo"]: s["sha"] for s in snaps} == allow
    assert all(set(s) == {"repo", "url", "sha", "languages", "dependencies", "layout", "paths", "problems"} for s in snaps)


def test_every_repo_is_connected_without_languages():
    strong = V1.edge_subgraph([e for e in V1.edges(keys=True) if e[2] not in {"USES_LANGUAGE", "USES_HELPER"}])
    biggest = max(nx.weakly_connected_components(strong), key=len)
    assert {n for k, n in biggest if k == "Repo"} == REPOS


def test_shared_features_meet():
    found = run_plan(V1, Plan(goal="feature", feature="로그인"))
    assert {"healing-forest-trip", "honey-voice-log", "pack-flow", "todo"} <= set(found.names)
    assert len(list(V1.predecessors(("Feature", "프롬프트 인젝션 방어")))) == 10


def test_light_agents_are_not_counted_as_agents():
    pick = lambda name: set(run_plan(V1, Plan(goal="repos", flags=[{"field": name, "value": "true"}])).names)
    assert pick("light_agent") == {"pack-flow", "llm-chatbot", "honey-voice-log"} and not pick("light_agent") & pick("uses_agent")
    assert [n for _, n in V1 if V1.nodes[_, n].get("team")] == ["pack-flow"]


def test_words_people_use():
    for word, name in {"드라마 뉴스레터": "drama-newsletter", "수파베이스": "Supabase", "쇼핑몰": "쇼핑·커머스", "블로그": "eple-lab.github.io",
                       "분류 성능 평가": "LLM 성능 평가", "구글 시트": "Google Sheets"}.items():
        assert search(V1, word)[0]["name"] == name, word
