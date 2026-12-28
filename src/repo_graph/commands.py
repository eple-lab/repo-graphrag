"""맨 위 실행 파일이 부르는 명령. 읽고, 만들고, output/에 저장한다.

하는 일
1. build: 스키마를 검사하고 전후 개수 표를 저장한다.
2. visualize: 전후 그래프를 같은 조건으로 그리고, 상세 층을 따로 그린다.

근거: docs/02-architecture.md 폴더 구조

이력
2026-12-28  eple  처음 작성 — 그래프 만들기와 시각화 명령
"""

from __future__ import annotations

import sys
from pathlib import Path

from repo_graph.domain.schema import DETAIL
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


def visualize(data: Path = Path("data/triples.json"), out: Path = Path("output")) -> int:
    from repo_graph.viz.render import render_html

    graphs = _load(data)
    if graphs is None:
        return 1
    v0, v1, full = graphs
    _save(out / "graph_v0.html", render_html(neighborhood(v0, START, RADIUS, LIMIT), "바꾸기 전 (v0): 무엇을 쓰나"))
    _save(out / "graph_v1.html", render_html(neighborhood(v1, START, RADIUS, LIMIT), "바꾼 후 (v1): 무엇을 어떤 구조로 만들었나"))
    detail = full.edge_subgraph([e for e in full.edges(keys=True) if e[2] in DETAIL])
    _save(out / "graph_detail.html", render_html(neighborhood(detail, START, RADIUS, LIMIT), "구현 사례 층: cue-route", spring=170))
    return 0
