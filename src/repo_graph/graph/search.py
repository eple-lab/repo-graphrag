"""사람이 쓴 말로 그래프의 노드를 찾는다. LLM을 쓰지 않는다.

하는 일
1. 이름과 별칭을 대소문자와 띄어쓰기를 무시하고 견준다.
2. 똑같음 → 앞부분이 같음 → 일부가 같음 → 문장 안에 이름이 들어 있음 → 설명에 들어 있음 순서로 돌려준다.
3. 문서 종류는 안에 든 파일 이름으로도 찾는다. 예전에 해 본 PoC를 주제로 찾기 위해서다.
4. 구현 사례는 기능으로 대신 찾는다. 기능에서 여러 저장소의 사례를 함께 볼 수 있기 때문이다.

근거: docs/03-graph-schema.md 별칭, docs/01-prd.md F-12, F-13

이력
2026-12-28  eple  처음 작성 — 이름·별칭 검색
2026-12-28  eple  언어와 보조 도구도 찾기
2026-12-28  eple  문서 종류 찾기
2026-12-29  eple  AI 모델을 정확한 이름으로도 찾기
"""

from __future__ import annotations

import re

import networkx as nx

MAX_QUERY = 100
KIND_ORDER = ["Feature", "Repo", "Tech", "Model", "Architecture", "Domain", "Service", "Database", "Deployment", "Metric",
              "DocKind", "Language", "Helper", "File", "Document"]


def fold(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


def _rank(query: str, words: list[str], summary: str) -> int | None:
    if query in words:
        return 0
    if any(w.startswith(query) for w in words):
        return 1
    if len(query) >= 2 and any(query in w for w in words):
        return 2
    if any(len(w) >= 2 and w in query for w in words):
        return 3
    if len(query) >= 2 and query in summary:
        return 4
    return None


def search(graph: nx.MultiDiGraph, text: str, limit: int = 12) -> list[dict]:
    """찾은 노드를 가까운 순서로 돌려준다. 빈 말이면 빈 목록이다."""
    query = fold(text[:MAX_QUERY])
    if not query:
        return []
    summaries: dict[tuple[str, str], str] = {}
    for head, tail, rel, edge in graph.edges(keys=True, data=True):
        if rel == "IMPLEMENTS":
            summaries[tail] = summaries.get(tail, "") + fold(graph.nodes[head].get("summary", ""))
        elif rel == "HAS_DOC":
            summaries[tail] = summaries.get(tail, "") + "\n".join(fold(f.rsplit("/", 1)[-1]) for f in edge["files"]) + "\n"
        elif rel == "USES_MODEL":
            summaries[tail] = summaries.get(tail, "") + "\n".join(map(fold, edge["packages"])) + "\n"
    found = []
    for (kind, name), data in graph.nodes(data=True):
        if kind not in KIND_ORDER:
            continue
        # 파일은 마지막 이름만 견준다. 경로에 든 저장소 이름 때문에 모든 파일이 나오는 것을 막는다
        words = [fold(name.rsplit("/", 1)[-1] if kind in {"File", "Document"} else name), *map(fold, data["aliases"])]
        rank = _rank(query, words, summaries.get((kind, name), ""))
        if rank is not None:
            found.append((rank, KIND_ORDER.index(kind), name, kind))
    return [{"type": kind, "name": name} for _, _, name, kind in sorted(found)[:limit]]
