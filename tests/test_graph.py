"""그래프 조립, 스키마 검사, 주변 자르기, 시각화를 확인한다.

이력
2026-12-28  eple  처음 작성 — 그래프와 시각화 테스트
2026-12-28  eple  약한 연결 켜고 끄기, 프로젝트별 상세 화면 테스트
"""

import json
import re
from pathlib import Path

import networkx as nx
import pytest

from repo_graph.commands import base_view, build, cards, detail_name, visualize
from repo_graph.domain.schema import SchemaError
from repo_graph.graph.store import counts, load_graph, neighborhood
from repo_graph.viz.render import render_html

DATA = Path(__file__).parent / "fixtures" / "four-repos" / "triples.json"
CUE = ("Repo", "cue-route")
REPOS = ["cue-route", "discord-newsletter", "healing-forest-trip", "json-viewer"]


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
                                                *(f"graph_detail_{r}.html" for r in REPOS)}
    assert build(tmp_path / "none.json", tmp_path) == 1
    assert "extract_relations" in capsys.readouterr().err


def test_counts_match_the_extractor():
    nodes, edges = counts(load_graph(DATA, "v1", detail=True))
    assert nodes["Implementation"] == 18 and nodes["File"] == 31 and edges["LOCATED_IN"] == 32


def extra(html):
    return json.loads(re.search(r'<script type="application/json" id="extra">(.*?)</script>', html, re.S)[1])


def counted(html):
    return tuple(int(re.search(rf'id="{key}-count">(\d+)<', html)[1]) for key in ("node", "edge"))


def test_weak_links_start_off_and_add_up_when_on(tmp_path):
    assert visualize(DATA, tmp_path) == 0
    html = (tmp_path / "graph_v1.html").read_text("utf-8")
    assert counted(html) == (18, 22)
    boxes = re.findall(r"<input[^>]*data-kind[^>]*>", html)
    assert len(boxes) == 2 and not any("checked" in box for box in boxes)
    weak = extra(html)["weak"]
    first = re.search(r"nodes = new vis\.DataSet\((\[.*?\])\);", html)[1]
    assert len(json.loads(first)) == 18 and not {n["id"] for n in weak["nodes"]} & {n["id"] for n in json.loads(first)}
    view = base_view(load_graph(DATA, "v1"))
    assert (18 + len(weak["nodes"]), 22 + len(weak["edges"])) == (view.number_of_nodes(), view.number_of_edges())
    assert {n["kind"] for n in weak["nodes"]} == {"Language", "Helper"} and view.number_of_nodes() <= 60
    v0 = (tmp_path / "graph_v0.html").read_text("utf-8")
    assert "data-kind=" not in v0 and "Language:Python" in v0


def test_cards_and_links_between_pages(tmp_path):
    assert visualize(DATA, tmp_path) == 0
    info = extra((tmp_path / "graph_v1.html").read_text("utf-8"))["cards"]
    assert info["Repo:cue-route"]["href"] == "graph_detail_cue-route.html"
    assert "패키지 이름: react, react-dom" in info["Tech:React"]["lines"]
    assert "쓰는 프로젝트: cue-route, healing-forest-trip" in info["Tech:React"]["lines"]
    page = (tmp_path / "graph_detail_json-viewer.html").read_text("utf-8")
    assert 'href="graph_v1.html">← 전체 그래프로' in page and 'href="graph_detail_cue-route.html"' in page
    assert 'href="graph_detail_json-viewer.html"' not in page


def test_detail_page_without_cases_is_still_made(tmp_path):
    data = json.loads(DATA.read_text("utf-8"))
    data["v1"]["detail"] = {"nodes": [], "triples": []}
    (tmp_path / "t.json").write_text(json.dumps(data), "utf-8")
    assert visualize(tmp_path / "t.json", tmp_path / "out") == 0
    page = (tmp_path / "out" / "graph_detail_cue-route.html").read_text("utf-8")
    assert counted(page) == (1, 0) and "아직 정리한 구현 사례가 없습니다." in page


def test_text_in_cards_cannot_leave_the_script():
    attack = "</script><script>alert(1)</script>"
    graph = load_graph(DATA, "v1")
    graph.nodes[CUE]["main_language"] = attack
    html = render_html(neighborhood(graph, CUE, 1, 60), "x", cards=cards(graph))
    assert attack not in html and attack in extra(html)["cards"]["Repo:cue-route"]["lines"][0]
    with pytest.raises(ValueError):
        detail_name("../x")
