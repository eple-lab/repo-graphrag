"""그래프 조립, 스키마 검사, 주변 자르기, 시각화를 확인한다.

이력
2026-12-28  eple  처음 작성 — 그래프와 시각화 테스트
"""

import json
import re
from pathlib import Path

import networkx as nx
import pytest

from repo_graph.commands import build, visualize
from repo_graph.domain.schema import SchemaError
from repo_graph.graph.store import counts, load_graph, neighborhood
from repo_graph.viz.render import render_html

DATA = Path(__file__).parents[1] / "data" / "triples.json"
CUE = ("Repo", "cue-route")


@pytest.mark.parametrize("version,detail,nodes,edges", [("v0", False, 33, 43), ("v1", False, 42, 46), ("v1", True, 123, 133)])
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
    assert "| **관계 합계** | **43** | **46** | **+3** |" in (tmp_path / "graph_counts.md").read_text("utf-8")
    assert {p.name for p in tmp_path.iterdir()} == {"graph_counts.md", "graph_v0.html", "graph_v1.html", "graph_detail.html"}
    assert build(tmp_path / "none.json", tmp_path) == 1
    assert "extract_relations" in capsys.readouterr().err


def test_counts_match_the_extractor():
    nodes, edges = counts(load_graph(DATA, "v1", detail=True))
    assert nodes["Implementation"] == 18 and nodes["File"] == 31 and edges["LOCATED_IN"] == 32
