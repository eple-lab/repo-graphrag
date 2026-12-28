"""맨 위 실행 파일이 부르는 명령. 읽고, 만들고, output/에 저장한다.

하는 일
1. build: 스키마를 검사하고 전후 개수 표를 저장한다.
2. visualize: 전후 그래프를 같은 조건으로 그리고, 상세 층은 기준 프로젝트 하나만 그린다(나머지는 사이트의 /graph).
   v1의 언어와 보조 도구는 꺼 둔 채 넣는다. 약한 연결을 뺀 주변을 먼저 자른 뒤 덧붙인다.
   vis-network는 output/lib에 한 벌만 두고 상대 경로로 부른다.

근거: docs/02-architecture.md 폴더 구조

이력
2026-12-28  eple  처음 작성 — 그래프 만들기와 시각화 명령
2026-12-28  eple  약한 연결 덧붙이기, 안내 칸, 프로젝트별 상세 화면
2026-12-28  eple  저장소 23개: 라이브러리 공유, 잘렸다는 안내, 상세는 하나만
2026-12-28  eple  문서 종류도 덧붙임
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import networkx as nx

from repo_graph.domain.schema import DETAIL, WEAK
from repo_graph.graph.store import comparison_table, counts, load_graph, neighborhood
from repo_graph.viz.render import VIS, cards, render_html

START, RADIUS, LIMIT = ("Repo", "cue-route"), 2, 60
LIB = "lib/vis-network.min.js"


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


def cut_note(graph: nx.MultiDiGraph) -> str:
    """주변이 노드 상한에 걸려 잘리면 화면에 적을 말."""
    whole = neighborhood(graph, START, RADIUS, graph.number_of_nodes())
    return f"가까운 것부터 {LIMIT}개만 그림" if whole.number_of_nodes() > LIMIT else ""


def strong_only(graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
    strong = graph.copy()
    strong.remove_edges_from([e for e in graph.edges(keys=True) if e[2] in WEAK])
    return strong


def base_view(graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """약한 연결 없이 주변을 자른 뒤, 거기 보이는 프로젝트의 언어, 보조 도구, 문서 종류를 덧붙인다."""
    near = neighborhood(strong_only(graph), START, RADIUS, LIMIT)
    weak = [e for e in graph.edges(keys=True) if e[2] in WEAK and e[0] in near]
    view = graph.subgraph([*near, *(tail for _, tail, _ in weak)]).copy()
    if view.number_of_nodes() > LIMIT:
        print(f"알림: 꺼 둔 항목을 모두 켜면 노드가 {view.number_of_nodes()}개로 {LIMIT}개를 넘습니다.", file=sys.stderr)
    return view


def detail_name(repo: str) -> str:
    """상세 화면 파일 이름. 저장소 이름이 폴더를 벗어나거나 링크를 깨면 ValueError를 낸다."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", repo):
        raise ValueError("파일 이름으로 쓸 수 없는 저장소 이름")
    return f"graph_detail_{repo}.html"


def visualize(data: Path = Path("data/triples.json"), out: Path = Path("output")) -> int:
    graphs = _load(data)
    if graphs is None:
        return 1
    v0, v1, full = graphs
    library = out / LIB
    library.parent.mkdir(parents=True, exist_ok=True)
    for file in (VIS, VIS.with_name("NOTICE.txt")):
        shutil.copyfile(file, library.with_name(file.name))
    repo = START[1]
    _save(out / "graph_v0.html", render_html(neighborhood(v0, START, RADIUS, LIMIT), "바꾸기 전 (v0): 무엇을 쓰나",
                                             cards=cards(v0), note=cut_note(v0), lib=LIB))
    info = cards(v1, lambda kind, name: detail_name(name) if (kind, name) == START else None)
    _save(out / "graph_v1.html", render_html(base_view(v1), "바꾼 후 (v1): 무엇을 어떤 구조로 만들었나", toggle=True,
                                             cards=info, note=cut_note(strong_only(v1)), lib=LIB))
    detail = full.edge_subgraph([e for e in full.edges(keys=True) if e[2] in DETAIL]).copy()
    detail.add_node(START)  # 구현 사례가 없어도 화면은 만든다
    near = neighborhood(detail, START, RADIUS, LIMIT)
    note = "" if near.number_of_edges() else "아직 정리한 구현 사례가 없습니다."
    _save(out / detail_name(repo), render_html(near, f"구현 사례 층: {repo}", spring=170, note=note, lib=LIB,
                                               links=[("← 전체 그래프로", "graph_v1.html")]))
    return 0
