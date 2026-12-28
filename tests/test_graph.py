"""그래프 조립, 스키마 검사, 주변 자르기, 시각화를 확인한다.

이력
2026-12-28  eple  처음 작성 — 그래프와 시각화 테스트
2026-12-28  eple  약한 연결 켜고 끄기, 프로젝트별 상세 화면 테스트
2026-12-28  eple  공유 라이브러리, 잘림 안내, 상세 하나만 남기기에 맞춤
"""

import json
import re
from pathlib import Path

import networkx as nx
import pytest

from repo_graph.commands import base_view, build, cards, detail_name, visualize
from repo_graph.domain.schema import SchemaError
from repo_graph.graph.store import counts, load_graph, neighborhood
from repo_graph.viz.render import graph_data, render_html

DATA = Path(__file__).parent / "fixtures" / "four-repos" / "triples.json"
CUE = ("Repo", "cue-route")


@pytest.mark.parametrize("version,detail,nodes,edges", [("v0", False, 33, 43), ("v1", False, 51, 63), ("v1", True, 132, 150)])
def test_sizes(version, detail, nodes, edges):
    graph = load_graph(DATA, version, detail)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == (nodes, edges)


def test_same_name_different_kind_stays_apart():
    graph = load_graph(DATA, "v1", detail=True)
    assert ("Architecture", "예약 실행") in graph and ("Feature", "예약 실행") in graph


@pytest.mark.parametrize("change", [{"r": "UNKNOWN"}, {"t_type": "Tech"}, {"t": "없는 노드"}, {"source": None}])
def test_broken_triple_is_rejected(tmp_path, change):
    data = json.loads(DATA.read_text("utf-8"))
    data["v0"]["triples"][0] |= change
    path = tmp_path / "t.json"
    path.write_text(json.dumps(data), "utf-8")
    with pytest.raises(SchemaError):
        load_graph(path, "v0")


def test_neighborhood_respects_radius_and_limit():
    graph = load_graph(DATA, "v1")
    near = neighborhood(graph, CUE, 1, 60)
    assert all(CUE in edge[:2] for edge in near.edges)
    small = neighborhood(graph, CUE, 2, 5)
    assert small.number_of_nodes() == 5 and CUE in small
    assert list(neighborhood(graph, CUE, 2, 60)) == list(neighborhood(graph, CUE, 2, 60))
    with pytest.raises(KeyError):
        neighborhood(graph, ("Repo", "없음"), 1, 5)


def test_weak_link_disappears_after_the_change():
    news, viewer = ("Repo", "discord-newsletter"), ("Repo", "json-viewer")
    v0 = load_graph(DATA, "v0").to_undirected()
    v1 = load_graph(DATA, "v1")
    tech = v1.edge_subgraph([e for e in v1.edges(keys=True) if e[2] in {"USES_TECH", "HAS_ARCHITECTURE"}]).to_undirected()
    assert nx.has_path(v0, news, viewer) and not nx.has_path(tech, news, viewer)


def test_html_has_no_outside_address_and_rejects_markup():
    html = render_html(neighborhood(load_graph(DATA, "v1"), CUE, 1, 60), "제목 <b>")
    assert "제목 &lt;b&gt;" in html
    assert not re.findall(r"<(?:script|link|img|iframe)\b[^>]*https?://", html)
    bad = nx.MultiDiGraph()
    bad.add_node(("Repo", "</script><script>alert(1)</script>"))
    with pytest.raises(ValueError):
        render_html(bad, "x")


def test_commands(tmp_path, capsys):
    assert build(DATA, tmp_path) == 0 and visualize(DATA, tmp_path) == 0
    assert "| **관계 합계** | **43** | **63** | **+20** |" in (tmp_path / "graph_counts.md").read_text("utf-8")
    assert {p.name for p in tmp_path.iterdir()} == {"graph_counts.md", "graph_v0.html", "graph_v1.html",
                                                "graph_detail_cue-route.html", "lib"}
    assert {p.name for p in (tmp_path / "lib").iterdir()} == {"vis-network.min.js", "NOTICE.txt"}
    for name in ("graph_v0.html", "graph_v1.html", "graph_detail_cue-route.html"):
        page = (tmp_path / name).read_text("utf-8")
        assert '<script src="lib/vis-network.min.js"></script>' in page and len(page) < 100_000
    assert build(tmp_path / "none.json", tmp_path) == 1
    assert "extract_relations" in capsys.readouterr().err


def test_counts_match_the_extractor():
    nodes, edges = counts(load_graph(DATA, "v1", detail=True))
    assert nodes["Implementation"] == 18 and nodes["File"] == 31 and edges["LOCATED_IN"] == 32


def extra(html):
    return json.loads(re.search(r'<script type="application/json" id="graph-data">(.*?)</script>', html, re.S)[1])


def counted(data):
    """처음에 보이는 노드와 관계 수. graph.js의 shown과 같은 규칙이다."""
    ids = {n["id"] for n in data["nodes"]
           if data["toggles"].get(n["kind"], True) and (not data["single"] or n["shared"])}
    return len(ids), sum(e["from"] in ids and e["to"] in ids for e in data["edges"])


def test_weak_links_start_off_and_add_up_when_on(tmp_path):
    assert visualize(DATA, tmp_path) == 0
    data = extra((tmp_path / "graph_v1.html").read_text("utf-8"))
    assert data["toggles"] == {"Language": False, "Helper": False} and data["single"] is False
    assert counted(data) == (18, 22)
    view = base_view(load_graph(DATA, "v1"))
    assert (len(data["nodes"]), len(data["edges"])) == (view.number_of_nodes(), view.number_of_edges())
    assert view.number_of_nodes() <= 60 and data["note"] == ""
    v0 = extra((tmp_path / "graph_v0.html").read_text("utf-8"))
    assert v0["toggles"] == {} and "Language:Python" in {n["id"] for n in v0["nodes"]}


def test_cut_views_say_so(tmp_path, monkeypatch):
    monkeypatch.setattr("repo_graph.commands.LIMIT", 5)
    assert visualize(DATA, tmp_path) == 0
    for name in ("graph_v0.html", "graph_v1.html"):
        assert extra((tmp_path / name).read_text("utf-8"))["note"] == "가까운 것부터 5개만 그림"


def test_only_shared_nodes_and_projects_start_on():
    graph = load_graph(DATA, "v1")
    data = graph_data(graph, toggles={"Tech": True, "Library": True}, single=True)
    shared = {n["id"]: n["shared"] for n in data["nodes"]}
    assert shared["Tech:React"] and shared["Repo:cue-route"] and not all(shared.values())
    assert data["toggles"] == {"Tech": True}


def test_cards_and_links_between_pages(tmp_path):
    assert visualize(DATA, tmp_path) == 0
    info = extra((tmp_path / "graph_v1.html").read_text("utf-8"))["cards"]
    assert info["Repo:cue-route"]["href"] == "graph_detail_cue-route.html"
    assert info["Repo:healing-forest-trip"]["href"] is None
    assert "에이전트: 에이전트" in info["Repo:cue-route"]["lines"]
    assert "패키지 이름: react, react-dom" in info["Tech:React"]["lines"]
    assert info["Tech:React"]["chips_title"] == "쓰는 프로젝트 2곳"
    assert info["Tech:React"]["chips"] == ["Repo:cue-route", "Repo:healing-forest-trip"]
    page = (tmp_path / "graph_detail_cue-route.html").read_text("utf-8")
    assert 'href="graph_v1.html">← 전체 그래프로' in page and "graph_detail_json-viewer" not in page


def test_cards_mark_light_agents_and_teams():
    graph = load_graph(DATA, "v1")
    graph.nodes[CUE].update(uses_agent=False, light_agent=True, team=True)
    lines = cards(graph)["Repo:cue-route"]["lines"]
    assert "에이전트: 경량 에이전트" in lines and "팀 프로젝트" in lines


def test_detail_page_without_cases_is_still_made(tmp_path):
    data = json.loads(DATA.read_text("utf-8"))
    data["v1"]["detail"] = {"nodes": [], "triples": []}
    (tmp_path / "t.json").write_text(json.dumps(data), "utf-8")
    assert visualize(tmp_path / "t.json", tmp_path / "out") == 0
    page = extra((tmp_path / "out" / "graph_detail_cue-route.html").read_text("utf-8"))
    assert counted(page) == (1, 0) and page["note"] == "아직 정리한 구현 사례가 없습니다."


def test_text_in_cards_cannot_leave_the_script():
    attack = "</script><script>alert(1)</script>"
    graph = load_graph(DATA, "v1")
    graph.nodes[CUE]["main_language"] = attack
    html = render_html(neighborhood(graph, CUE, 1, 60), "x", cards=cards(graph))
    assert attack not in html and attack in extra(html)["cards"]["Repo:cue-route"]["lines"][0]
    with pytest.raises(ValueError):
        detail_name("../x")
