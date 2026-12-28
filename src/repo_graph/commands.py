"""맨 위 실행 파일이 부르는 명령. 읽고, 만들고, output/에 저장한다.

하는 일
1. build: 스키마를 검사하고 전후 개수 표를 저장한다.
2. visualize: 전후 그래프를 같은 조건으로 그리고, 상세 층을 프로젝트마다 따로 그린다.
   v1의 언어와 보조 도구는 꺼 둔 채 넣는다. 약한 연결을 뺀 주변을 먼저 자른 뒤 덧붙인다.

근거: docs/02-architecture.md 폴더 구조

이력
2026-12-28  eple  처음 작성 — 그래프 만들기와 시각화 명령
2026-12-28  eple  약한 연결 덧붙이기, 안내 칸, 프로젝트별 상세 화면
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import networkx as nx

from repo_graph.domain.schema import DETAIL, WEAK
from repo_graph.graph.store import comparison_table, counts, load_graph, neighborhood

START, RADIUS, LIMIT = ("Repo", "cue-route"), 2, 60


def _load(data: Path) -> tuple | None:
    try:
        return load_graph(data, "v0"), load_graph(data, "v1"), load_graph(data, "v1", detail=True)
    except FileNotFoundError:
        print("data/triples.json이 없습니다. 먼저 tools/extract_relations.py를 실행하세요.", file=sys.stderr)
    except (KeyError, TypeError, ValueError) as err:
        print(f"그래프 데이터가 올바르지 않습니다.\n{err}", file=sys.stderr)
    return None


def _save(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8", newline="\n")
    print(f"저장: {path.as_posix()}")


def build(data: Path = Path("data/triples.json"), out: Path = Path("output")) -> int:
    graphs = _load(data)
    if graphs is None:
        return 1
    v0, v1, full = graphs
    nodes, edges = counts(full)
    kinds = [k for pair in DETAIL.values() for k in pair if k != "Repo"]
    detail = [f"| {k} | {nodes[k]} |" for k in dict.fromkeys(kinds)] + [f"| {r} | {edges[r]} |" for r in DETAIL]
    text = "\n".join(["# 그래프 개수", "", "`build_graph.py`가 만든 표입니다.", "", "## 기본 층: 바꾸기 전과 후", "",
                      comparison_table(v0, v1), "", "## v1 상세 층", "", "| 종류 | 개수 |", "| --- | ---: |", *detail, ""])
    _save(out / "graph_counts.md", text)
    print(comparison_table(v0, v1))
    return 0


def base_view(graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """약한 연결 없이 주변을 자른 뒤, 거기 보이는 프로젝트의 언어와 보조 도구를 덧붙인다."""
    strong = graph.copy()
    strong.remove_edges_from([e for e in graph.edges(keys=True) if e[2] in WEAK])
    near = neighborhood(strong, START, RADIUS, LIMIT)
    weak = [e for e in graph.edges(keys=True) if e[2] in WEAK and e[0] in near]
    view = graph.subgraph([*near, *(tail for _, tail, _ in weak)]).copy()
    if view.number_of_nodes() > LIMIT:
        print(f"알림: 언어와 보조 도구를 켜면 노드가 {view.number_of_nodes()}개로 {LIMIT}개를 넘습니다.", file=sys.stderr)
    return view


def detail_name(repo: str) -> str:
    """상세 화면 파일 이름. 저장소 이름이 폴더를 벗어나거나 링크를 깨면 ValueError를 낸다."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", repo):
        raise ValueError("파일 이름으로 쓸 수 없는 저장소 이름")
    return f"graph_detail_{repo}.html"


def cards(graph: nx.MultiDiGraph) -> dict[str, dict]:
    """프로젝트와 기술 노드를 눌렀을 때 보일 안내. 쓰는 프로젝트는 잘라 내기 전 그래프에서 센다."""
    out = {}
    for (kind, name), info in graph.nodes(data=True):
        if kind == "Repo":
            out[f"{kind}:{name}"] = {"title": name, "href": detail_name(name), "lines": [
                f"주요 언어: {info.get('main_language') or '알 수 없음'}",
                f"Agent: {'있음' if info.get('uses_agent') else '없음'}",
                f"3D: {'있음' if info.get('uses_3d') else '없음'}"]}
        elif kind == "Tech":
            used = sorted(graph.in_edges((kind, name), data="packages"))
            packages = sorted({p for *_, names in used for p in names or []})
            out[f"{kind}:{name}"] = {"title": name, "href": None, "lines": [
                f"패키지 이름: {', '.join(packages) or '기록 없음'}",
                f"쓰는 프로젝트: {', '.join(head[1] for head, *_ in used)}"]}
    return out


def visualize(data: Path = Path("data/triples.json"), out: Path = Path("output")) -> int:
    from repo_graph.viz.render import render_html

    graphs = _load(data)
    if graphs is None:
        return 1
    v0, v1, full = graphs
    _save(out / "graph_v0.html", render_html(neighborhood(v0, START, RADIUS, LIMIT), "바꾸기 전 (v0): 무엇을 쓰나"))
    view = base_view(v1)
    info = {key: value for key, value in cards(v1).items() if tuple(key.split(":", 1)) in view}
    _save(out / "graph_v1.html", render_html(view, "바꾼 후 (v1): 무엇을 어떤 구조로 만들었나", toggle=True, cards=info))
    detail = full.edge_subgraph([e for e in full.edges(keys=True) if e[2] in DETAIL]).copy()
    repos = sorted(name for kind, name in full if kind == "Repo")
    for repo in repos:
        detail.add_node(("Repo", repo))  # 구현 사례가 없어도 화면은 만든다
        near = neighborhood(detail, ("Repo", repo), RADIUS, LIMIT)
        links = [("← 전체 그래프로", "graph_v1.html"),
                 *((other, None if other == repo else detail_name(other)) for other in repos)]
        note = "" if near.number_of_edges() else "아직 정리한 구현 사례가 없습니다."
        _save(out / detail_name(repo), render_html(near, f"구현 사례 층: {repo}", spring=170, links=links, note=note))
    return 0
