"""triples.json을 메모리 그래프로 만들고 주변을 잘라 낸다.

하는 일
1. 판(v0, v1)과 상세 층 여부를 골라 스키마를 검사한 뒤 networkx 그래프로 만든다.
2. 시작 노드에서 방향을 무시하고 정한 반경과 노드 수까지만 잘라 낸다. 순서는 항상 같다.
3. 개수를 세고 전후를 비교한 표를 만든다.

근거: docs/03-graph-schema.md 기대 개수, 시각화 비교 조건

이력
2026-12-28  eple  처음 작성 — 그래프 조립, 주변 자르기, 개수 비교
2026-12-28  eple  기술 관계의 원래 패키지 이름도 읽음
2026-12-28  eple  숨김 문자나 지시문이 든 노드 글이 있으면 켜지지 않게 함
2026-12-28  eple  문서 종류 관계의 파일 목록도 읽음
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import networkx as nx

from repo_graph.domain.schema import DETAIL, SCHEMAS, check
from repo_graph.graph import guard

Key = tuple[str, str]  # (종류, 이름). 종류가 다르면 이름이 같아도 다른 노드다


def load_graph(path: Path, version: str, detail: bool = False) -> nx.MultiDiGraph:
    """그래프를 읽는다. detail은 v1에서만 쓸 수 있다. 스키마가 틀리면 SchemaError를 낸다."""
    data = json.loads(path.read_text("utf-8"))[version]
    nodes, triples, allowed = list(data["nodes"]), list(data["triples"]), dict(SCHEMAS[version])
    if detail:
        nodes += data["detail"]["nodes"]
        triples += data["detail"]["triples"]
        allowed |= DETAIL
    check(triples, nodes, allowed)
    guard.check([*nodes, *data["repos"]])
    repos = {r["name"]: r for r in data["repos"]}
    graph = nx.MultiDiGraph(version=version)
    for node in nodes:
        extra = repos.get(node["name"], {}) if node["type"] == "Repo" else {}
        graph.add_node((node["type"], node["name"]), **{**extra, **node})
    for t in triples:
        graph.add_edge((t["h_type"], t["h"]), (t["t_type"], t["t"]), key=t["r"],
                       source=t["source"], method=t["method"], packages=t.get("packages", []), files=t.get("files", []))
    return graph


def neighborhood(graph: nx.MultiDiGraph, start: Key, radius: int, limit: int) -> nx.MultiDiGraph:
    """시작 노드에서 가까운 순서로 limit개까지 남긴다. 시작 노드가 없으면 KeyError를 낸다."""
    if start not in graph:
        raise KeyError(start)
    picked, frontier = [start], [start]
    seen = {start}
    for _ in range(radius):
        following = []
        for node in frontier:
            for other in sorted({*graph.predecessors(node), *graph.successors(node)} - seen):
                if len(picked) >= limit:
                    return graph.subgraph(picked).copy()
                seen.add(other)
                picked.append(other)
                following.append(other)
        frontier = following
    return graph.subgraph(picked).copy()


def counts(graph: nx.MultiDiGraph) -> tuple[Counter, Counter]:
    return Counter(kind for kind, _ in graph.nodes), Counter(rel for _, _, rel in graph.edges(keys=True))


def comparison_table(before: nx.MultiDiGraph, after: nx.MultiDiGraph) -> str:
    """전후 개수를 마크다운 표로 만든다."""
    lines = ["| | v0 | v1 | 변화 |", "| --- | ---: | ---: | ---: |"]
    for old, new, total in zip(counts(before), counts(after), ("노드 합계", "관계 합계"), strict=True):
        for name in [*old, *(n for n in new if n not in old)]:
            lines.append(f"| {name} | {old[name]} | {new[name]} | {new[name] - old[name]:+d} |")
        a, b = old.total(), new.total()
        lines.append(f"| **{total}** | **{a}** | **{b}** | **{b - a:+d}** |")
    return "\n".join(lines)
