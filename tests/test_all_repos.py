"""공개 저장소 23개로 늘린 실제 데이터가 온전한지 확인한다.

근거: docs/decisions/0013-all-public-repos.md

이력
2026-12-28  eple  처음 작성 — 23개 데이터 테스트
2026-12-28  eple  문서 종류와 생성일 확인 추가
2026-12-29  eple  AI 모델 확인 추가
"""

import json
from dataclasses import asdict
from pathlib import Path

import networkx as nx

from repo_graph.agent.plan import Plan
from repo_graph.agent.prompts import wrap_facts
from repo_graph.domain.schema import WEAK
from repo_graph.graph.query import run_plan
from repo_graph.graph.search import search
from repo_graph.graph.store import load_graph
from repo_graph.viz.render import cards, graph_data
from repo_graph.web.server import more_link

DATA = Path(__file__).parents[1] / "data"
V0, V1 = load_graph(DATA / "triples.json", "v0"), load_graph(DATA / "triples.json", "v1", detail=True)
REPOS = {n for k, n in V1 if k == "Repo"}


def test_sizes():
    assert len(REPOS) == 23 and (V0.number_of_nodes(), V0.number_of_edges()) == (77, 146)
    base = load_graph(DATA / "triples.json", "v1")
    assert (base.number_of_nodes(), base.number_of_edges()) == (157, 461)
    assert (V1.number_of_nodes(), V1.number_of_edges()) == (157 + 315, 461 + 396)


def test_snapshots_match_the_allow_list_and_hold_no_text():
    allow = {r["name"]: r["sha"] for r in json.loads((DATA / "repos.json").read_text("utf-8"))["repos"]}
    snaps = [json.loads(p.read_text("utf-8")) for p in (DATA / "snapshot").glob("*.json")]
    assert {s["repo"]: s["sha"] for s in snaps} == allow
    assert all(set(s) == {"repo", "url", "sha", "created_at", "languages", "dependencies", "layout", "paths", "problems"} for s in snaps)


def test_every_repo_is_connected_without_languages():
    strong = V1.edge_subgraph([e for e in V1.edges(keys=True) if e[2] not in WEAK])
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


def test_run_environments():
    users = lambda name: {n for _, n in V1.predecessors(("Service", name))}
    assert users("Google Colab") == {"3d-viewer", "docu-revive-ocr", "flux-pose-controller", "task-hive"}
    assert users("ngrok") == {"book-paper-library", "llm-chatbot", "task-hive"}


def test_words_people_use():
    for word, name in {"드라마 뉴스레터": "drama-newsletter", "수파베이스": "Supabase", "쇼핑몰": "쇼핑·커머스", "블로그": "eple-lab.github.io", "휴고": "Hugo", "클로드": "Claude", "gpt-6-luna": "GPT", "env": "환경 설정 예시",
                       "분류 성능 평가": "LLM 성능 평가", "구글 시트": "Google Sheets", "코랩": "Google Colab", "PRD": "기획·PRD", "목업": "목업·시안", "보안": "보안 문서",
                       "player-sync": "PoC"}.items():
        assert search(V1, word)[0]["name"] == name, word


def test_check_questions_have_reachable_answers():
    """원본에서 따로 계산한 정답을 조회 코드가 찾는지 본다."""
    cond = lambda r, v=None, x=False: {"relation": r, "value": v, "exclude": x}
    flag = lambda f, v: {"field": f, "value": v}
    plans = {
        "C-01": Plan(goal="repos", conditions=[cond("USES_TECH", "LangGraph")]),
        "C-02": Plan(goal="values", repos=["cue-route", "healing-forest-trip"], relations=["USES_TECH"], shared=True),
        "C-03": Plan(goal="values", repos=["json-viewer", "discord-newsletter"], relations=["USES_TECH"], shared=True),
        "C-04": Plan(goal="connect", repos=["discord-newsletter", "healing-forest-trip"], relations=["USES_TECH"]),
        "C-05": Plan(goal="repos", conditions=[cond("HAS_ARCHITECTURE", "에이전트 워크플로"), cond("HAS_ARCHITECTURE", "풀스택 웹")]),
        "C-06": Plan(goal="values", repos=["discord-newsletter"], relations=["HAS_ARCHITECTURE"]),
        "C-07": Plan(goal="repos", conditions=[cond("USES_TECH", "React")], flags=[flag("uses_3d", "true")]),
        "C-08": Plan(goal="values", relations=["USES_TECH"], conditions=[cond("HAS_ARCHITECTURE", "에이전트 워크플로")], shared=True),
        "C-09": Plan(goal="repos", conditions=[cond("USES_LANGUAGE", "JavaScript")]),
        "C-10": Plan(goal="repos", conditions=[cond("USES_TECH", "React")], flags=[flag("uses_3d", "false")]),
        "C-11": Plan(goal="repos", conditions=[cond("MEASURED_BY", None, True)], flags=[flag("uses_agent", "true")]),
        "C-12": Plan(goal="feature", feature="로그인"),
        "C-13": Plan(goal="repos", conditions=[cond("USES_MODEL", "Qwen")]),
        "C-15": Plan(goal="repos", conditions=[cond("HAS_DOC", "보안 문서")], flags=[flag("uses_agent", "true")]),
        "C-16": Plan(goal="repos", conditions=[cond("HAS_DOC", "PoC")]),
        "C-17": Plan(goal="repos", conditions=[cond("HAS_DOC", "목업"), cond("HAS_DOC", "PoC", True)]),
    }
    for check in json.loads((DATA / "checks.json").read_text("utf-8")):
        if check["id"] in plans:
            found = run_plan(V1, plans[check["id"]])
            names = {n for n in found.names if check["id"] != "C-04" or n in REPOS}
            assert names == set(check["expected_names"]), check["id"]
            got = {(f["h"], f["r"], f["t"]) for f in found.facts + found.rejected}
            assert {tuple(g) for g in check["gold_facts"]} <= got, check["id"]


def test_documents_mockups_and_pocs():
    users = lambda name: {n for _, n in V1.predecessors(("DocKind", name))}
    assert users("PoC") == {"cue-route", "pack-flow", "task-hive"}
    assert users("목업·시안") == {"book-paper-library", "context-lab", "cue-route", "pack-flow"}
    assert len(users("환경 설정 예시")) == 10 and len(users("보안 문서")) == 11 and len(users("기획·PRD")) == 19
    snaps = {p.stem: set(json.loads(p.read_text("utf-8"))["paths"]) for p in (DATA / "snapshot").glob("*.json")}
    seen = [(h[1], f) for h, t, files in V1.edges(data="files") if t[0] == "DocKind" for f in files]
    assert len(seen) == len(set(seen)) and all(f in snaps[repo] for repo, f in seen)


def test_documents_do_not_join_projects_unless_asked():
    pair = ["json-viewer", "yolo-beat"]
    plain = run_plan(V1, Plan(goal="connect", repos=pair))
    asked = run_plan(V1, Plan(goal="connect", repos=pair, relations=["HAS_DOC"]))
    assert "HAS_DOC" not in {f["r"] for f in plain.facts} and "기획·PRD" in asked.names


def test_cards_show_dates_and_own_work():
    info = cards(V1, more_link)
    cue = info["Repo:cue-route"]
    assert "저장소 생성일: 2026-12-23" in cue["lines"] and any(line.startswith("PoC: 파일") for line in cue["lines"])
    assert "저장소 생성일: 2026-12-08" in info["Repo:json-viewer"]["lines"]
    assert info["DocKind:PoC"]["href"] == "/#DocKind%3APoC" and info["DocKind:PoC"]["chips"] == ["Repo:cue-route", "Repo:pack-flow", "Repo:task-hive"]
    assert info["Tech:React"]["href"] is None
    assert "claude-haiku-5-5" in info["Model:Claude"]["names"] and info["Model:Claude"]["chips_title"] == "쓰는 프로젝트 5곳"


def test_every_line_has_evidence_to_open():
    """선을 누르면 보일 근거. 파일이 아닌 것은 언어 API뿐이고, 파일은 모두 고정한 커밋의 주소로 열린다."""
    shas = {r["name"]: r["sha"] for r in json.loads((DATA / "repos.json").read_text("utf-8"))["repos"]}
    for edge in graph_data(V1)["edges"]:
        assert edge["sources"], edge
        for source in edge["sources"]:
            if source["url"] is None:
                assert source["path"] == "GitHub 언어 API"
            else:
                assert source["url"].startswith(f"https://github.com/eple-lab/{edge['repo']}/blob/{shas[edge['repo']]}/")


def test_models_join_projects_by_family():
    users = lambda name: {n for _, n in V1.predecessors(("Model", name))}
    assert users("Claude") == {"context-lab", "cue-route", "discord-newsletter", "drama-newsletter", "news-pick"}
    assert users("GPT") == {"cs-router-agent", "cue-route", "discord-newsletter", "drama-newsletter"}
    assert users("Qwen") == {"book-paper-library", "flux-pose-controller", "llm-chatbot", "pack-flow", "task-hive"}
    found = run_plan(V1, Plan(goal="repos", conditions=[{"relation": "USES_MODEL", "value": "gpt-6-luna"}]))
    assert next(f["exact"] for f in found.facts if f["h"] == "cs-router-agent") == ["gpt-6-luna", "gpt-5.6-luna", "gpt-5.6-terra"]
    assert '"cs-router-agent", "USES_MODEL", "GPT", "gpt-6-luna, ' in wrap_facts("q", asdict(found), [])
