"""질문 하나에 답하는 LangGraph 에이전트.

하는 일
1. parse(LLM): 조회 계획을 고른다. → retrieve(코드): 이름을 노드에 잇고 그래프를 조회한다.
2. 찾은 것이 없으면 no_evidence로 가서 LLM을 더 부르지 않고 근거가 없다고 답한다.
3. answer(LLM): 찾은 사실로 답을 쓴다. → check(코드): 답에 나온 이름이 근거에 있는지 본다.
4. 근거에 없는 이름이 나오면 그 답을 버리고 조회 결과를 그대로 보여 준다.
5. 모델이 답할 이름이 없다고 하면 조회 결과로 바꾸지 않고, 근거가 부족하다고 답한다.

근거: docs/02-architecture.md 에이전트 흐름

이력
2026-12-28  eple  처음 작성 — 에이전트
2026-12-28  eple  평가를 위해 검사 전의 모델 답을 남김
2026-12-28  eple  모델이 바르게 거절한 답을 조회 결과로 바꾸던 버그 고침
2026-12-29  eple  정확한 AI 모델 이름도 근거로 봄
"""

from __future__ import annotations

from dataclasses import asdict
from typing import TypedDict

import networkx as nx
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from repo_graph.agent.plan import Plan, plan_schema
from repo_graph.agent.prompts import ANSWER, ANSWER_SCHEMA, GUARD, plan_prompt, wrap_facts, wrap_question
from repo_graph.graph.query import Found, LinkError, relations_of, run_plan
from repo_graph.graph.search import fold
from repo_graph.llm.base import LLMClient

MAX_QUESTION = 300
EMPTY = asdict(Found())


class State(TypedDict, total=False):
    question: str
    graph_version: str
    plan: dict
    found: dict
    names: list[str]
    answer: str
    model_answer: str
    model_names: list[str]
    failure_stage: str | None
    calls: int
    tokens: dict


def _add(state: State, usage: dict) -> dict:
    before = state.get("tokens") or {"input": 0, "output": 0}
    return {"calls": state.get("calls", 0) + 1, "tokens": {k: before[k] + usage.get(k, 0) for k in before}}


def _evidence_names(found: dict) -> set[str]:
    facts = found["facts"] + found["rejected"]
    exact = {fold(name) for f in facts for name in f.get("exact", [])}
    return exact | {fold(str(f[side])) for f in facts for side in ("h", "t")} | {fold(n) for n in found["names"] + found["unknown"]}


def _plain(found: dict) -> str:
    return f"조회한 결과는 {', '.join(found['names'])}입니다."


def build_agent(graph: nx.MultiDiGraph, llm: LLMClient):
    """그래프와 LLM을 끼운 에이전트를 만든다. 같은 코드에 v0과 v1을 바꿔 끼운다."""
    kinds = relations_of(graph)
    listed = {rel: sorted({t[1] for _, t, r in graph.edges(keys=True) if r == rel}) for rel in kinds}
    repos = sorted(n for k, n in graph if k == "Repo")
    features = sorted(n for k, n in graph if k == "Feature")
    has_flags = any("uses_agent" in d for _, d in graph.nodes(data=True))
    system = plan_prompt(repos, listed, features, has_flags)
    schema = plan_schema(list(kinds), has_flags, bool(features))
    everything = {fold(n): n for k, n in graph if len(fold(n)) >= 3}

    def parse(state: State) -> State:
        raw, usage = llm.complete(system, wrap_question(state["question"]), schema)
        try:
            plan = Plan.model_validate(raw).model_dump()
        except ValidationError:
            plan = Plan(goal="unknown").model_dump()
        return {"plan": plan, **_add(state, usage)}

    def retrieve(state: State) -> State:
        try:
            found = asdict(run_plan(graph, Plan.model_validate(state["plan"])))
        except LinkError:
            return {"found": EMPTY, "failure_stage": "link"}
        return {"found": found, "failure_stage": None if found["names"] else "retrieve"}

    def no_evidence(state: State) -> State:
        text = "그래프에 근거가 없어 답할 수 없습니다."
        if state["found"]["unknown"]:
            text += f" 확인하지 않은 프로젝트: {', '.join(state['found']['unknown'])}."
        return {"answer": text, "names": []}

    def answer(state: State) -> State:
        raw, usage = llm.complete(GUARD + "\n" + ANSWER,
                                  wrap_facts(state["question"], state["found"], state["plan"]["unsupported"]), ANSWER_SCHEMA)
        names = raw.get("names")
        valid = isinstance(names, list) and all(isinstance(n, str) for n in names) and isinstance(raw.get("answer"), str)
        text, names = (raw["answer"][:1000], names) if valid else ("", [])
        # 검사에서 버려도 모델이 무엇이라 했는지는 남긴다. 평가의 충실도는 이 값으로 잰다
        return {"answer": text, "names": names, "model_answer": text, "model_names": names, **_add(state, usage)}

    def check(state: State) -> State:
        if state["answer"] and not state["names"]:
            missing = state["plan"]["unsupported"]
            text = "찾은 사실만으로는 답할 수 없습니다." + (f" 확인하지 못한 조건: {', '.join(missing)}." if missing else "")
            return {"answer": text, "failure_stage": "declined"}
        known = _evidence_names(state["found"])
        said, asked = fold(state["answer"]), fold(state["question"])
        # 그래프에 있지만 이번에 찾지 않은 이름을 답에 섞었는지도 본다
        stray = [w for w in everything if w in said and w not in asked and not any(w in k for k in known)]
        if state["answer"] and state["names"] and not stray and all(fold(n) in known for n in state["names"]):
            return {"failure_stage": None}
        return {"answer": _plain(state["found"]), "names": state["found"]["names"], "failure_stage": "answer"}

    flow = StateGraph(State)
    for name, node in (("parse", parse), ("retrieve", retrieve), ("no_evidence", no_evidence), ("answer_with_facts", answer), ("check", check)):
        flow.add_node(name, node)
    flow.add_edge(START, "parse")
    flow.add_edge("parse", "retrieve")
    flow.add_conditional_edges("retrieve", lambda s: "answer_with_facts" if s["found"]["names"] else "no_evidence",
                               ["answer_with_facts", "no_evidence"])
    flow.add_edge("answer_with_facts", "check")
    flow.add_edge("check", END)
    flow.add_edge("no_evidence", END)
    return flow.compile()


def ask(graph: nx.MultiDiGraph, llm: LLMClient, question: str) -> State:
    """질문 하나를 끝까지 돌린다. 빈 질문과 너무 긴 질문은 ValueError를 낸다."""
    question = question.strip()
    if not question or len(question) > MAX_QUESTION:
        raise ValueError(f"질문은 1자에서 {MAX_QUESTION}자까지 쓸 수 있어요.")
    return build_agent(graph, llm).invoke({"question": question, "graph_version": graph.graph["version"]})
