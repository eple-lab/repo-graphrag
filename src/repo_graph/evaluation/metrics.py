"""한 문항의 결과를 정답과 견주어 그래프, 검색, 생성 지표를 낸다. LLM을 쓰지 않는다.

하는 일
1. v0의 패키지 이름을 v1의 기술 이름으로 바꿔 같은 사실로 센다.
2. 문항마다 지표를 내고, 문항 평균으로 모은다. 해당 없는 칸은 None으로 두고 평균에서 뺀다.
3. 충실도는 검사에서 버리기 전의 모델 답으로 잰다.

근거: docs/08-evaluation.md

이력
2026-12-28  eple  처음 작성 — 지표 계산
2026-12-28  eple  v0에서 언어로 이은 답을 관계 선택 정답으로 보지 않음
2026-12-29  eple  v1에만 돌리는 문항의 평균을 따로 냄
"""

from __future__ import annotations

import networkx as nx

from repo_graph.graph.query import LinkError, link
from repo_graph.graph.search import fold

Fact = tuple[str, str, str]


def fact(h: str, r: str, t: object, tech: dict[str, str]) -> Fact:
    """전후를 견줄 수 있게 이름과 관계를 맞춘다. 주요 언어도 '그 언어가 들어 있다'는 사실로 센다."""
    if r == "DEPENDS_ON":
        r, t = "USES_TECH", tech.get(str(t), t)
    if r == "main_language":
        r = "USES_LANGUAGE"
    return h, r, str(t)


def graph_facts(graph: nx.MultiDiGraph, tech: dict[str, str]) -> set[Fact]:
    facts = {fact(h[1], r, t[1], tech) for h, t, r in graph.edges(keys=True)}
    for (kind, name), data in graph.nodes(data=True):
        if kind == "Repo":
            facts |= {fact(name, k, data[k], tech) for k in ("uses_agent", "uses_3d", "main_language") if data.get(k) is not None}
            facts |= {(name, "MEASURED_BY", "없음") for _ in [0] if "Metric" in data.get("absent", [])}
    return facts


def f1(got: set[str], want: set[str]) -> float:
    hit = len(got & want)
    return 2 * hit / (len(got) + len(want)) if hit else 0.0


def _linked(graph: nx.MultiDiGraph, plan: dict) -> set[str]:
    """계획에 적힌 이름이 실제로 이어진 노드들."""
    words = [(r, {"Repo"}) for r in plan["repos"]]
    words += [(c["value"], {k for k, _ in graph} - {"Repo"}) for c in plan["conditions"] if c["value"]]
    words += [(plan["feature"], {"Feature"})] if plan["goal"] == "feature" and plan["feature"] else []
    found = set()
    for text, kinds in words:
        try:
            found.add(link(graph, text, kinds)[1])
        except LinkError:
            found.add(f"못 찾음: {text}")
    return found


def score(check: dict, state: dict, graph: nx.MultiDiGraph, tech: dict[str, str]) -> dict:
    """한 문항의 지표. 값은 0~1 또는 해당 없음(None)."""
    old = graph.graph["version"] == "v0"
    found, plan = state["found"], state["plan"]
    named = {fold(tech.get(n, n)) for n in state["names"]}
    wanted = {fold(n) for n in check["expected_names"]}
    result: dict = {"refusal": None, "answer_f1": None, "coverage": None, "recall": None, "precision": None,
                    "path": None, "entity": None, "relation": None, "faithful": None, "exclude": None}
    if check.get("refuse"):
        result["refusal"] = float(not state["names"])
    else:
        gold = {fact(*g, tech) for g in check["gold_facts"]}
        got = {fact(f["h"], f["r"], f["t"], tech) for f in found["facts"] + found["rejected"]}
        result["coverage"] = len(gold & graph_facts(graph, tech)) / len(gold)
        result["recall"] = len(gold & got) / len(gold)
        result["precision"] = len(gold & got) / len(got) if got else 0.0
        result["answer_f1"] = f1(named, wanted)
        if check.get("multi_step"):
            result["path"] = float(result["recall"] == 1)
    if not check.get("extra") and (not old or check["v0_can_answer"]):
        entities = check.get("v0_entities", check["entities"]) if old else check["entities"]
        relations = check.get("v0_relations", check["relations"]) if old else check["relations"]
        chosen = {*plan["relations"], *(c["relation"] for c in plan["conditions"]), *(f["field"] for f in plan["flags"])}
        chosen |= {"feature"} if plan["goal"] == "feature" else set()
        chosen = {"USES_TECH" if r == "DEPENDS_ON" else r for r in chosen}
        # v0에는 구조가 없으므로 고를 수 있는 것만 정답으로 본다
        if old:
            relations = [r for r in relations if r in ("USES_TECH", "USES_LANGUAGE")]
        result["entity"] = float({fold(tech.get(e, e)) for e in _linked(graph, plan)} == {fold(e) for e in entities})
        result["relation"] = float(chosen == set(relations))
    if state.get("model_names"):
        known = {fold(str(f[s])) for f in found["facts"] + found["rejected"] for s in ("h", "t")} | {fold(n) for n in found["names"]}
        said = {fold(n) for n in state["model_names"]}
        result["faithful"] = len(said & known) / len(said)
    if check.get("must_exclude") and not old:
        result["exclude"] = float(bool(named) and not named & {fold(n) for n in check["must_exclude"]})
    return result


def means_by_group(scores: dict[tuple[str, str], dict], checks: dict[str, dict]) -> dict[str, dict]:
    """v0과 v1은 둘 다 돌린 문항만 평균 낸다. v1에만 돌린 문항을 섞으면 같은 문항을 견준 것이 아니게 된다."""
    group = lambda check_id, version: "only" if checks[check_id].get("only") else version
    return {name: average([s for (i, v), s in scores.items() if group(i, v) == name]) for name in ("v0", "v1", "only")}


def average(rows: list[dict]) -> dict:
    """지표마다 (평균, 잰 문항 수). 잰 문항이 없으면 (None, 0)."""
    result = {}
    for name in rows[0] if rows else []:
        values = [r[name] for r in rows if r[name] is not None]
        result[name] = (sum(values) / len(values) if values else None, len(values))
    return result
