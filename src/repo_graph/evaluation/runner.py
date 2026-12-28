"""확인 문항을 전후 그래프에 돌리고, 끊겨도 이어서 할 수 있게 문항마다 저장한다.

하는 일
1. 호출 사이를 쉬고, 정한 호출 수를 넘으면 멈춘다. 한도 오류는 기다렸다가 다시 부르되 횟수를 제한한다.
2. 모델, 데이터, 지시문, 문항이 모두 같을 때만 앞의 결과를 이어 쓴다.
3. only가 적힌 문항은 그 그래프에만 돌리고, 평균도 따로 낸다. v0에 물을 것이 없는 문항에 호출을 쓰지 않는다.
4. 지표 표와, 사람이 판정할 표(CSV)를 만든다. 이미 적은 판정은 답이 같으면 지우지 않는다.

근거: docs/08-evaluation.md 재는 규칙

이력
2026-12-28  eple  처음 작성 — 평가 실행
2026-12-29  eple  v1에만 돌리는 문항 추가, 결과에 질문도 저장
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path

from repo_graph.agent import flow, plan, prompts
from repo_graph.evaluation.metrics import means_by_group, score
from repo_graph.graph import query, store
from repo_graph.llm.base import LLMBusyError, LLMClient

LABELS = {
    "coverage": "① 기준 사실 커버리지", "entity": "② 시작 노드 정확도", "relation": "② 관계 선택 정확도", "recall": "② Context Recall",
    "precision": "② Context Precision", "path": "② 여러 단계 경로 성공률", "answer_f1": "③ 답변 F1", "faithful": "③ 충실도 (검사 전)",
    "refusal": "③ 거절 정확도", "exclude": "③ 제외 조건 정확도",
}
COLUMNS = ["id", "question", "expected", "graph", "answer", "verdict", "cause", "judged_by", "judged_at"]


class BudgetError(Exception):
    """정한 호출 수를 다 썼다."""


class PacedLLM:
    """호출 수를 세고 천천히 부른다. tries는 한도 오류로 다시 부를 수 있는 전체 횟수다."""

    def __init__(self, llm: LLMClient, budget: int, pause: float = 5, tries: int = 8, wait: float = 30,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.model, self._llm, self.budget, self.used, self.busy = llm.model, llm, budget, 0, 0
        self._pause, self._tries, self._wait, self._sleep = pause, tries, wait, sleep

    def complete(self, system: str, user: str, schema: dict) -> tuple[dict, dict]:
        while True:
            if self.used >= self.budget:
                raise BudgetError
            self._sleep(self._pause)
            self.used += 1
            try:
                return self._llm.complete(system, user, schema)
            except LLMBusyError:
                self.busy += 1
                if self.busy > self._tries:
                    raise
                self._sleep(self._wait)


def fingerprint(model: str, data: Path) -> str:
    """결과에 영향을 주는 것들의 지문. 하나라도 바뀌면 처음부터 다시 잰다."""
    parts = [model.encode(), *(p.read_bytes() for p in (data / "triples.json", data / "checks.json"))]
    parts += [Path(m.__file__).read_bytes() for m in (flow, plan, prompts, query)]
    return hashlib.sha256(b"\0".join(parts)).hexdigest()[:16]


def load_tech(data: Path) -> dict[str, str]:
    names = json.loads((data / "tech_names.json").read_text("utf-8"))["tech"]
    return {package: tech for tech, packages in names.items() for package in packages}


def run(llm: PacedLLM, data: Path, out: Path, say: Callable[[str], None] = print) -> dict:
    """남은 문항을 돌린다. 중간에 멈추면 거기까지 저장돼 있다."""
    path, mark = out / "results.json", fingerprint(llm.model, data)
    saved = json.loads(path.read_text("utf-8")) if path.exists() else {}
    if saved.get("fingerprint") != mark:
        saved = {"fingerprint": mark, "model": llm.model, "started": time.strftime("%Y-%m-%d %H:%M"), "rows": []}
    checks = json.loads((data / "checks.json").read_text("utf-8"))
    graphs = {v: store.load_graph(data / "triples.json", v, detail=v == "v1") for v in ("v0", "v1")}
    done = {(r["id"], r["graph"]) for r in saved["rows"]}
    out.mkdir(parents=True, exist_ok=True)
    for check in checks:
        for version, graph in graphs.items():
            if (check["id"], version) in done or check.get("only", version) != version:
                continue
            begin = time.monotonic()
            state = flow.ask(graph, llm, check["question"])
            row = {"id": check["id"], "question": check["question"], "graph": version, "seconds": round(time.monotonic() - begin, 1)}
            row |= {k: state.get(k) for k in ("answer", "names", "model_answer", "model_names", "failure_stage", "calls", "tokens", "plan", "found")}
            saved["rows"].append(row)
            path.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")
            say(f"{check['id']} {version}  호출 {state['calls']}  {state['answer'][:70]}")
    return saved


def report(saved: dict, data: Path, out: Path) -> str:
    """저장한 결과로 지표 표와 판정 표를 만든다. 모델을 부르지 않으므로 여러 번 돌려도 된다."""
    checks = {c["id"]: c for c in json.loads((data / "checks.json").read_text("utf-8"))}
    tech = load_tech(data)
    graphs = {v: store.load_graph(data / "triples.json", v, detail=v == "v1") for v in ("v0", "v1")}
    rows = sorted(saved["rows"], key=lambda r: (r["id"], r["graph"]))
    scores = {(r["id"], r["graph"]): score(checks[r["id"]], r, graphs[r["graph"]], tech) for r in rows}
    means = means_by_group(scores, checks)
    only = [r["id"] for r in rows if checks[r["id"]].get("only")]
    head = " v1만 있는 문항 |" if only else ""

    def cell(value: tuple | None) -> str:
        return "해당 없음" if not value or value[0] is None else f"{value[0]:.3f} ({value[1]})"

    lines = ["# 평가 결과", "", f"`evaluate.py`가 만든 표입니다. 모델 `{saved['model']}`, 시작 {saved['started']}, 실행 1번.", "",
             "## 지표 평균", "괄호는 잰 문항 수입니다.", "", "| 지표 | v0 | v1 |" + head, "| --- | ---: | ---: |" + (" ---: |" if only else "")]
    if only:
        lines[-2:-2] = [f"v0과 v1은 둘 다 돌린 문항만 평균 냈습니다. {only[0]}~{only[-1]}은 v0에 없는 정보를 물어 v1에만 돌렸습니다.", ""]
    lines += [f"| {label} | {cell(means['v0'].get(k))} | {cell(means['v1'].get(k))} |" + (f" {cell(means['only'].get(k))} |" if only else "") for k, label in LABELS.items()]
    lines += ["", "## 사용량", "", "| | v0 | v1 |", "| --- | ---: | ---: |"]
    for label, pick in (("모델 호출", lambda r: r["calls"]), ("입력 토큰", lambda r: r["tokens"]["input"]), ("출력 토큰", lambda r: r["tokens"]["output"])):
        lines.append(f"| {label} | " + " | ".join(f"{sum(pick(r) for r in rows if r['graph'] == v):,}" for v in graphs) + " |")
    lines += ["", "## 문항별", "", "| 문항 | 그래프 | Recall | Precision | 답변 F1 | 거절 | 멈춘 곳 | 답 |", "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |"]
    show = lambda x: "" if x is None else f"{x:.2f}"
    for r in rows:
        s = scores[r["id"], r["graph"]]
        text = r["answer"].replace("|", "/").replace("\n", " ")
        lines.append(f"| {r['id']} | {r['graph']} | {show(s['recall'])} | {show(s['precision'])} | {show(s['answer_f1'])} | {show(s['refusal'])} | {r['failure_stage'] or ''} | {text} |")
    text = "\n".join(lines) + "\n"
    (out / "report.md").write_text(text, "utf-8", newline="\n")
    _write_sheet(rows, checks, out / "checks.csv")
    return text


def _write_sheet(rows: list[dict], checks: dict, path: Path) -> None:
    """사람이 판정할 표. 엑셀에서 한글이 깨지지 않게 BOM을 붙인다."""
    old = {}
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            old = {(r["id"], r["graph"], r["answer"]): r for r in csv.DictReader(f)}
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        for r in rows:
            check = checks[r["id"]]
            kept = old.get((r["id"], r["graph"], r["answer"]), {})
            writer.writerow({"id": r["id"], "question": check["question"], "expected": ", ".join(check["expected_names"]) or "근거 없음",
                             "graph": r["graph"], "answer": r["answer"], **{k: kept.get(k, "") for k in COLUMNS[5:]}})
