"""조회 계획대로 그래프에서 사실을 찾는다. LLM을 쓰지 않는다.

하는 일
1. 사람이 쓴 이름을 이름과 별칭으로 노드에 잇는다. 하나로 정할 수 없으면 잇지 않는다.
2. 찾은 삼중항과 속성을 출처와 함께 돌려준다.
3. 부정 조건에서는 '없음을 확인함'만 답에 쓰고, 확인하지 않은 프로젝트는 unknown으로 따로 돌려준다.

근거: docs/decisions/0009-more-nodes-and-aliases.md, docs/03-graph-schema.md

이력
2026-12-28  eple  처음 작성 — 계획 실행
2026-12-28  eple  뺀 프로젝트가 왜 후보였는지도 남김
2026-12-28  eple  관계를 고르지 않고 이을 때 언어와 보조 도구는 빼기
2026-12-28  eple  저장소가 늘어 길을 12개까지 보고, 조건으로 고른 이유도 남김
2026-12-28  eple  문서 종류도 모두 읽은 것으로 봄
2026-12-29  eple  AI 모델의 정확한 이름을 사실에 함께 남김
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import islice

import networkx as nx

from repo_graph.domain.schema import DETAIL, SCHEMAS, WEAK
from repo_graph.graph.search import fold

Key = tuple[str, str]
# 의존성 파일, 언어 API, 파일 목록에서 모두 읽으므로, 관계가 없으면 없는 것으로 본다
COMPLETE = {"USES_LANGUAGE", "DEPENDS_ON", "USES_TECH", "USES_HELPER", "HAS_DOC"}
MAX_STEPS = 6
MAX_PATHS = 12


class LinkError(LookupError):
    """질문에 나온 이름을 그래프에서 찾지 못했다."""


@dataclass
class Found:
    """조회 결과. names는 답의 후보, facts는 근거다."""

    names: list[str] = field(default_factory=list)
    facts: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    paths: list[list[str]] = field(default_factory=list)


def relations_of(graph: nx.MultiDiGraph) -> dict[str, str]:
    """이 그래프에서 고를 수 있는 관계와 도착 노드의 종류."""
    return {rel: tail for rel, (_, tail) in SCHEMAS[graph.graph["version"]].items()}


def link(graph: nx.MultiDiGraph, text: str, kinds: set[str]) -> Key:
    """이름과 별칭이 똑같은 노드를 먼저, 없으면 일부가 같은 노드가 하나뿐일 때만 고른다."""
    query, close = fold(text), []
    for key, data in graph.nodes(data=True):
        if key[0] not in kinds:
            continue
        words = [fold(key[1]), *map(fold, data["aliases"])]
        if query in words:
            return key
        if len(query) >= 2 and any(query in w or (len(w) >= 3 and w in query) for w in words):
            close.append(key)
    if len(close) != 1:
        raise LinkError(text)
    return close[0]


def _edge(graph: nx.MultiDiGraph, head: Key, tail: Key, rel: str) -> dict:
    edge = graph.edges[head, tail, rel]
    exact = {"exact": edge["packages"]} if rel == "USES_MODEL" else {}  # 노드는 계열이라 정확한 이름이 따로 필요하다
    return {"h": head[1], "r": rel, "t": tail[1], "t_type": tail[0], "source": edge["source"], **exact}


def _flag(graph: nx.MultiDiGraph, repo: Key, name: str) -> dict:
    return {"h": repo[1], "r": name, "t": graph.nodes[repo].get(name), "t_type": "속성", "source": None}


def _repos(graph: nx.MultiDiGraph) -> list[Key]:
    return sorted(k for k in graph if k[0] == "Repo")


def _tails(graph: nx.MultiDiGraph, repo: Key, rel: str) -> list[Key]:
    return sorted(t for _, t, r in graph.out_edges(repo, keys=True) if r == rel)


def _test(graph: nx.MultiDiGraph, repo: Key, rel: str, kind: str, target: Key | None, exclude: bool):
    """(맞나, 근거). 확인하지 않아 알 수 없으면 맞나가 None이다."""
    tails = _tails(graph, repo, rel)
    hits = [t for t in tails if target is None or t == target]
    if hits:
        return not exclude, [_edge(graph, repo, t, rel) for t in hits]
    known = bool(tails) or rel in COMPLETE or kind in graph.nodes[repo].get("absent", [])
    if not known:
        return None, []
    return exclude, [{"h": repo[1], "r": rel, "t": f"{target[1]} 없음" if target else "없음", "t_type": "없음", "source": None}]


def _same(value, wanted: str) -> bool:
    if isinstance(value, bool):
        return fold(wanted) in ({"true", "예", "사용"} if value else {"false", "아니요", "사용안함"})
    return fold(str(value)) == fold(wanted)


def select_repos(graph: nx.MultiDiGraph, plan) -> Found:
    """모든 조건에 맞는 프로젝트를 고른다."""
    kinds, found = relations_of(graph), Found()
    checks = [(c.relation, kinds[c.relation], link(graph, c.value, {kinds[c.relation]}) if c.value else None, c.exclude)
              for c in plan.conditions]
    for repo in _repos(graph):
        facts, verdicts = [], []
        for rel, kind, target, exclude in checks:
            ok, evidence = _test(graph, repo, rel, kind, target, exclude)
            verdicts.append((ok, evidence, exclude))
            facts += evidence
        for flag in plan.flags:
            value = graph.nodes[repo].get(flag.field)
            ok = None if value is None else _same(value, flag.value) != flag.exclude
            evidence = [] if value is None else [_flag(graph, repo, flag.field)]
            verdicts.append((ok, evidence, flag.exclude))
            facts += evidence
        if all(ok for ok, *_ in verdicts):
            found.names.append(repo[1])
            found.facts += facts
        elif any(ok is False for ok, *_ in verdicts):
            # 긍정 조건에 맞았던 프로젝트만, 왜 후보였고 왜 빠졌는지 함께 남긴다. '3D를 안 쓴다'에만 맞은 곳은 거의 모두라 뜻이 없다
            if any(ok and not exclude for ok, _, exclude in verdicts):
                found.rejected += facts
        else:
            found.unknown.append(repo[1])
    return found


def list_values(graph: nx.MultiDiGraph, plan) -> Found:
    """프로젝트가 가진 값을 모은다. shared면 모두에 있는 값만 남긴다."""
    if plan.repos:
        repos, found = [link(graph, r, {"Repo"}) for r in plan.repos], Found()
    else:
        picked = select_repos(graph, plan)
        repos = [("Repo", n) for n in picked.names]
        found = Found(facts=picked.facts, unknown=picked.unknown)
    if not repos or not plan.relations:
        return Found(unknown=found.unknown)
    per_repo = [{(t, rel) for rel in plan.relations for t in _tails(graph, repo, rel)} for repo in repos]
    keep = set.intersection(*per_repo) if plan.shared else set.union(*per_repo)
    found.names = sorted({t[1] for t, _ in keep})
    found.facts += [_edge(graph, repo, t, rel) for repo, own in zip(repos, per_repo, strict=True) for t, rel in sorted(own & keep)]
    if not found.names:
        found.facts = []
    return found


def connect(graph: nx.MultiDiGraph, plan) -> Found:
    """두 프로젝트를 잇는 가장 짧은 길을 찾는다. 고른 관계만 지나고, 고르지 않았으면 약한 연결은 뺀다."""
    if len(plan.repos) != 2:
        raise LinkError("이을 프로젝트 두 개")
    start, end = (link(graph, r, {"Repo"}) for r in plan.repos)
    allowed = set(plan.relations or relations_of(graph).keys() - WEAK)
    links = nx.Graph()
    for head, tail, rel in sorted(graph.edges(keys=True)):
        if rel in allowed:
            links.add_edge(head, tail, rel=rel, head=head, tail=tail)
    found = Found()
    if start == end or start not in links or end not in links or not nx.has_path(links, start, end):
        return found
    if nx.shortest_path_length(links, start, end) > MAX_STEPS:
        return found
    seen = set()
    for path in islice(nx.all_shortest_paths(links, start, end), MAX_PATHS):
        found.paths.append([name for _, name in path])
        for a, b in zip(path, path[1:]):
            e = links.edges[a, b]
            if (e["head"], e["tail"]) not in seen:
                seen.add((e["head"], e["tail"]))
                found.facts.append(_edge(graph, e["head"], e["tail"], e["rel"]))
        found.names += [n for kind, n in path[1:-1] if n not in found.names]
    return found


def find_feature(graph: nx.MultiDiGraph, plan) -> Found:
    """기능을 만든 프로젝트, 파일, 이유 문서를 찾는다. 먼저 볼 곳을 앞에 둔다."""
    feature = link(graph, plan.feature or "", {"Feature"})
    found = Found()
    wanted = {link(graph, r, {"Repo"})[1] for r in plan.repos}
    cases = sorted(graph.predecessors(feature), key=lambda k: (graph.nodes[k]["first_choice"] is not True, k))
    for case in cases:
        repo = next(h for h in graph.predecessors(case) if h[0] == "Repo")
        if wanted and repo[1] not in wanted:
            continue
        found.names.append(repo[1])
        found.facts.append(_edge(graph, repo, case, "HAS_IMPLEMENTATION"))
        for tail in sorted(graph.successors(case)):
            rel = next(r for r in graph[case][tail] if r in DETAIL)
            found.facts.append(_edge(graph, case, tail, rel))
            if tail[0] != "Feature":
                found.names.append(tail[1])
    return found


def run_plan(graph: nx.MultiDiGraph, plan) -> Found:
    """계획을 실행한다. 이름을 못 찾으면 LinkError를 낸다."""
    allowed = relations_of(graph)
    if not {*plan.relations, *(c.relation for c in plan.conditions)} <= allowed.keys():
        raise LinkError("이 그래프에 없는 관계")
    if plan.goal == "repos":
        return select_repos(graph, plan) if plan.conditions or plan.flags else Found()
    if plan.goal == "values":
        return list_values(graph, plan)
    if plan.goal == "connect":
        return connect(graph, plan)
    if plan.goal == "feature":
        return find_feature(graph, plan)
    return Found()
