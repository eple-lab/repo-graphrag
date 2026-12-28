"""채점 코드를 정답을 아는 가짜 모델과 일부러 틀리는 모델로 확인한다.

이력
2026-12-28  eple  처음 작성 — 지표, 이어 하기, 호출 제한 테스트
2026-12-29  eple  v1에만 돌리는 문항 테스트
"""

import csv
import json
import shutil
from pathlib import Path

import pytest

from repo_graph.evaluation.runner import BudgetError, PacedLLM, report, run
from repo_graph.llm.base import LLMBusyError

DATA = Path(__file__).parent / "fixtures" / "four-repos"
CHECKS = {c["question"]: c for c in json.loads((DATA / "checks.json").read_text("utf-8"))}


def cond(relation, value=None, exclude=False):
    return {"relation": relation, "value": value, "exclude": exclude}


def flag(field, value, exclude=False):
    return {"field": field, "value": value, "exclude": exclude}


N, C, H, J = "discord-newsletter", "cue-route", "healing-forest-trip", "json-viewer"
PLANS = {
    "C-01": {"goal": "repos", "conditions": [cond("USES_TECH", "LangGraph")]},
    "C-02": {"goal": "values", "repos": [C, H], "relations": ["USES_TECH"], "shared": True},
    "C-03": {"goal": "connect", "repos": [J, N], "relations": ["USES_TECH", "HAS_ARCHITECTURE"]},
    "C-04": {"goal": "connect", "repos": [N, H], "relations": ["USES_TECH"]},
    "C-05": {"goal": "repos", "conditions": [cond("HAS_ARCHITECTURE", "에이전트 워크플로"), cond("HAS_ARCHITECTURE", "풀스택 웹")]},
    "C-06": {"goal": "values", "repos": [N], "relations": ["HAS_ARCHITECTURE"]},
    "C-07": {"goal": "repos", "conditions": [cond("USES_TECH", "React")], "flags": [flag("uses_3d", "true")]},
    "C-08": {"goal": "values", "relations": ["USES_TECH"], "flags": [flag("uses_agent", "true")], "shared": True},
    "C-09": {"goal": "repos", "conditions": [cond("USES_LANGUAGE", "JavaScript")]},
    "C-10": {"goal": "repos", "conditions": [cond("USES_TECH", "React")], "flags": [flag("uses_3d", "true", True)]},
    "C-11": {"goal": "repos", "conditions": [cond("MEASURED_BY", None, True)], "flags": [flag("uses_agent", "true")]},
    "C-12": {"goal": "feature", "feature": "프롬프트 인젝션 방어"},
}
OLD = {"C-01": {"goal": "repos", "conditions": [cond("DEPENDS_ON", "LangGraph")]}, "C-02": PLANS["C-02"] | {"relations": ["DEPENDS_ON"]},
       "C-03": PLANS["C-03"] | {"relations": ["DEPENDS_ON"]}, "C-04": PLANS["C-04"] | {"relations": ["DEPENDS_ON"]},
       "C-09": {"goal": "repos", "conditions": [cond("USES_LANGUAGE", "JavaScript")]}}


class Oracle:
    """항상 옳은 계획을 내고, 조회 결과의 정답 이름만 말한다."""

    model = "oracle"

    def __init__(self, names=None):
        self.names, self.calls = names, 0

    def complete(self, system, user, schema):
        self.calls += 1
        check = CHECKS[user.split("<question>")[1].split("</question>")[0]]
        if "goal" in schema["properties"]:
            plans = PLANS if "HAS_ARCHITECTURE" in system else OLD
            return plans.get(check["id"], {"goal": "unknown"}), {"input": 1, "output": 1}
        names = self.names or [n for n in check["expected_names"] if f'"{n}"' in user] or ["CSS"]
        if self.names is None and "HAS_ARCHITECTURE" not in user and check["id"] == "C-02" and '"react"' in user:
            names = ["react", "react-dom"]
        return {"answer": ", ".join(names), "names": names}, {"input": 1, "output": 1}


@pytest.fixture
def data(tmp_path):
    shutil.copytree(DATA, tmp_path / "data", ignore=shutil.ignore_patterns("snapshot"))
    return tmp_path / "data"


def paced(llm, budget=60, **more):
    return PacedLLM(llm, budget, sleep=lambda s: None, **more)


def means(text):
    rows = [line.strip("| ").split(" | ") for line in text.splitlines() if line.startswith("| ")]
    return {r[0]: [c.split(" ")[0] for c in r[1:]] for r in rows if len(r) == 3}


def test_perfect_model_reaches_the_ceiling(data, tmp_path):
    text = report(run(paced(Oracle()), data, tmp_path / "out", lambda s: None), data, tmp_path / "out")
    got = means(text)
    assert got["① 기준 사실 커버리지"] == ["0.527", "1.000"]
    assert got["② Context Recall"][1] == "1.000" and got["③ 거절 정확도"] == ["1.000", "1.000"]
    for name in ("② 시작 노드 정확도", "② 관계 선택 정확도"):
        assert got[name] == ["1.000", "1.000"]
    assert got["③ 충실도 (검사 전)"] == ["1.000", "1.000"] and got["③ 제외 조건 정확도"][1] == "1.000"
    assert got["③ 답변 F1"][1] == "1.000"


def test_made_up_names_lower_faithfulness(data, tmp_path):
    text = report(run(paced(Oracle(["Vue"])), data, tmp_path / "out", lambda s: None), data, tmp_path / "out")
    assert means(text)["③ 충실도 (검사 전)"] == ["0.000", "0.000"]


def test_stops_at_the_budget_and_resumes(data, tmp_path):
    out = tmp_path / "out"
    with pytest.raises(BudgetError):
        run(paced(Oracle(), 7), data, out, lambda s: None)
    first = json.loads((out / "results.json").read_text("utf-8"))["rows"]
    llm = Oracle()
    saved = run(paced(llm), data, out, lambda s: None)
    assert saved["rows"][:len(first)] == first and len(saved["rows"]) == 26
    assert llm.calls == sum(r["calls"] for r in saved["rows"][len(first):]) <= 48


def test_changed_data_starts_over(data, tmp_path):
    out = tmp_path / "out"
    run(paced(Oracle()), data, out, lambda s: None)
    (data / "checks.json").write_text((data / "checks.json").read_text("utf-8") + "\n", "utf-8")
    llm = Oracle()
    run(paced(llm), data, out, lambda s: None)
    assert llm.calls > 26


def test_busy_model_is_retried_but_not_forever():
    class Busy:
        model = "busy"

        def __init__(self, times):
            self.times = times

        def complete(self, *a):
            self.times -= 1
            if self.times >= 0:
                raise LLMBusyError("429")
            return {}, {}

    llm = paced(Busy(2))
    llm.complete("", "", {})
    assert (llm.used, llm.busy) == (3, 2)
    with pytest.raises(LLMBusyError):
        paced(Busy(99), tries=3).complete("", "", {})


def test_verdicts_survive_a_new_report(data, tmp_path):
    out = tmp_path / "out"
    saved = run(paced(Oracle()), data, out, lambda s: None)
    report(saved, data, out)
    sheet = out / "checks.csv"
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig", newline="")))
    rows[0]["verdict"] = "맞음"
    with sheet.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    report(saved, data, out)
    assert next(csv.DictReader(sheet.open(encoding="utf-8-sig", newline="")))["verdict"] == "맞음"


def test_questions_only_for_v1_do_not_touch_the_comparison(data, tmp_path):
    before = means(report(run(paced(Oracle()), data, tmp_path / "a", lambda s: None), data, tmp_path / "a"))
    checks = json.loads((data / "checks.json").read_text("utf-8"))
    extra = {**next(c for c in checks if c["id"] == "C-01"), "id": "C-99", "only": "v1"}
    (data / "checks.json").write_text(json.dumps([*checks, extra], ensure_ascii=False), "utf-8")
    saved = run(paced(Oracle()), data, tmp_path / "b", lambda s: None)
    assert [r["graph"] for r in saved["rows"] if r["id"] == "C-99"] == ["v1"]
    text = report(saved, data, tmp_path / "b")
    table = {r[0]: r[1:] for r in (line.strip("| ").split(" | ") for line in text.splitlines() if line.startswith("| ")) if len(r) == 4}
    assert {k: [c.split(" ")[0] for c in table[k][:2]] for k in before if k[0] in "①②③"} == {k: v for k, v in before.items() if k[0] in "①②③"}
    assert table["③ 답변 F1"][2] == "1.000 (1)"
