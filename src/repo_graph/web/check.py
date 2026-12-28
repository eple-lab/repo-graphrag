"""결과 확인 화면. 문항마다 v0과 v1의 답을 나란히 놓고 사람이 읽어 판정하게 돕는다.

하는 일
1. 저장된 평가 결과를 켤 때 한 번 읽는다. 없거나 깨졌으면 그 사실만 알리고 서버는 그대로 둔다.
2. 문항 하나를 고르면 답, 멈춘 곳, 지표, 조회한 사실과 뺀 것, 부분 그래프를 두 그래프 나란히 보여 준다.
3. 읽기 전용이다. 모델을 부르지 않고 키를 받지 않는다. 판정은 사람이 CSV에 적는다.
4. 화면에 넣는 글은 모두 이스케이프하고, 그래프는 격리한 틀(sandbox iframe) 안에 그린다.
5. 바깥 주소로 나가는 것(사용 통계, 외부 글꼴, 공유 링크)을 쓰지 않는다. gradio는 붙일 때만 불러온다.

근거: docs/decisions/0011-two-screens.md, docs/05-check-questions.md, docs/08-evaluation.md

이력
2026-12-28  eple  처음 작성 — Gradio 결과 확인 화면
"""

from __future__ import annotations

import json
import logging
import os
import re
from html import escape
from pathlib import Path

import networkx as nx
from fastapi import FastAPI

from repo_graph.evaluation.metrics import average, score
from repo_graph.evaluation.runner import LABELS, fingerprint, load_tech
from repo_graph.graph.store import load_graph
from repo_graph.viz.render import LABELS as KINDS
from repo_graph.viz.render import render_html

PATH = "/check"
VERSIONS = {"v0": "v0 · 바꾸기 전 그래프", "v1": "v1 · 바꾼 뒤 그래프"}
# 관계 이름은 static/ask.js의 RELATION과 같게 둔다. 거기에 없는 언어, 보조 도구, 라이브러리 관계는 여기서 정한다
RELATION = {
    "USES_TECH": "쓰는 기술", "HAS_ARCHITECTURE": "아키텍처", "IN_DOMAIN": "도메인", "INTEGRATES_WITH": "외부 서비스",
    "MEASURED_BY": "평가지표", "DEPLOYED_ON": "배포", "USES_DATABASE": "DB", "HAS_IMPLEMENTATION": "구현 사례",
    "IMPLEMENTS": "기능", "LOCATED_IN": "파일", "EXPLAINED_BY": "이유 문서", "uses_agent": "에이전트", "uses_3d": "3D",
    "main_language": "주요 언어", "USES_LANGUAGE": "언어", "USES_HELPER": "보조 도구", "DEPENDS_ON": "쓰는 라이브러리",
}
FROM_CASE = {"IMPLEMENTS", "LOCATED_IN", "EXPLAINED_BY"}  # 구현 사례에서 나가는 관계. 나머지는 프로젝트에서 나간다
# 그래프가 자리를 잡으면 멈추고 틀에 맞춘다. 그대로 두면 노드가 틀 밖으로 밀려난다
FIT = ("<script>network.once('stabilizationIterationsDone', () => { network.setOptions({ physics: false }); network.fit() });"
       "addEventListener('resize', () => network.fit())</script>")
STOPPED = {
    None: "멈추지 않고 끝까지 답함",
    "link": "질문에 나온 이름을 그래프에서 찾지 못함",
    "retrieve": "조건에 맞는 사실이 그래프에서 나오지 않음",
    "declined": "사실은 찾았지만 답하기에 모자란다고 모델이 답함",
    "answer": "모델 답에 근거 없는 내용이 있어 조회 결과로 바꿈",
}
CSS = """
.ck-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; align-items: start; }
.ck-card { border: 1px solid var(--border-color-primary); border-radius: 12px; padding: 16px 18px; min-width: 0;
  background: var(--block-background-fill); overflow-wrap: anywhere; }
.ck-card h2 { margin: 0 0 8px; font-size: 16px; color: var(--ck-mint); }
.ck-card h3 { margin: 18px 0 6px; font-size: 14px; color: var(--body-text-color-subdued); }
.ck-card p { margin: 6px 0; }
.ck-answer { font-size: 17px; }
.ck-warn { border-color: #b5651d; }
.ck-muted { color: var(--body-text-color-subdued); font-size: 14px; }
.ck-question { margin-bottom: 16px; }
.ck-question .ck-answer { font-weight: 700; }
.ck-scroll { max-height: 320px; overflow: auto; scrollbar-width: thin; }
.ck-card table { width: 100%; border-collapse: collapse; font-size: 14px; }
.ck-card th, .ck-card td { text-align: left; vertical-align: top; padding: 5px 8px 5px 0;
  border: 0; border-top: 1px solid var(--border-color-primary); }
.ck-card th { color: var(--body-text-color-subdued); font-weight: 600; }
.ck-card td.ck-num, .ck-card th.ck-num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.ck-card iframe { width: 100%; height: 520px; border: 1px solid var(--border-color-primary); border-radius: 10px; background: #fff; }
.ck-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px 20px; }
.ck-head h1 { margin: 0; font-size: 20px; }
.ck-head a { color: var(--ck-mint); }
.ck-card summary { cursor: pointer; font-weight: 700; }
.ck-means { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 8px; margin: 0; }
.ck-means div { border-top: 1px solid var(--border-color-primary); padding-top: 4px; }
.ck-means dt { font-size: 13px; color: var(--body-text-color-subdued); }
.ck-means dd { margin: 0; font-size: 14px; font-variant-numeric: tabular-nums; }
.gradio-container .form { margin-inline: 12px; width: auto; background: transparent; border: 0; box-shadow: none; }
.ck-pick input { padding-right: 28px; text-overflow: ellipsis; }
:root { --ck-mint: #0b7f75; }
.dark { --ck-mint: #14b8a6; }
@media (max-width: 860px) {
  .ck-grid { grid-template-columns: minmax(0, 1fr); }
  .ck-facts thead { display: none; }
  .ck-facts tr { display: block; border-top: 1px solid var(--border-color-primary); padding: 6px 0; }
  .ck-card .ck-facts td { display: block; border: 0; padding: 1px 0; }
}
"""
log = logging.getLogger("repo_graph.web")


class Results:
    """화면에 그릴 평가 결과. 지표는 켤 때 한 번 계산한다."""

    def __init__(self, data: Path, results: Path) -> None:
        saved = json.loads(results.read_text("utf-8"))
        checks = json.loads((data.parent / "checks.json").read_text("utf-8"))
        tech = load_tech(data.parent)
        graphs = {v: load_graph(data, v, detail=v == "v1") for v in VERSIONS}
        known = {c["id"] for c in checks}
        self.model, self.started = str(saved["model"]), str(saved["started"])
        # 결과를 잰 뒤에 그래프, 문항, 지시문, 조회 코드가 바뀌었으면 지표가 report.md와 달라질 수 있다
        self.stale = saved.get("fingerprint") != fingerprint(self.model, data.parent)
        self.rows = {(r["id"], r["graph"]): r for r in saved["rows"] if r["id"] in known}
        self.checks = {c["id"]: c for c in checks if any((c["id"], v) in self.rows for v in VERSIONS)}
        self.scores = {(i, v): score(self.checks[i], r, graphs[v], tech) for (i, v), r in self.rows.items()}
        self.means = {v: average([s for (_, g), s in self.scores.items() if g == v]) for v in VERSIONS}
        if not self.checks:
            raise LookupError("문항이 없음")


def _value(value: object) -> str:
    return "사용" if value is True else "사용 안 함" if value is False else str(value)


def _relation(name: str) -> str:
    return RELATION.get(name, "기타 관계")


def _table(title: str, facts: list[dict], empty: str) -> str:
    head = f"<h3>{title} {len(facts)}개</h3>"
    if not facts:
        return head + f'<p class="ck-muted">{empty}</p>'
    rows = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in (
            str(f["h"]), _relation(f["r"]), _value(f["t"]), str(f["source"]["path"]) if f["source"] else "확인한 값")) + "</tr>"
        for f in facts)
    return (head + '<div class="ck-scroll"><table class="ck-facts"><thead><tr><th>프로젝트</th><th>관계</th><th>값</th>'
            f"<th>출처 파일</th></tr></thead><tbody>{rows}</tbody></table></div>")


def fact_graph(facts: list[dict]) -> nx.MultiDiGraph:
    """조회한 사실만으로 그래프를 만든다. 속성 값(에이전트, 3D 등)과 '없음'은 노드로 그리지 않는다."""
    graph = nx.MultiDiGraph()
    for f in facts:
        head = ("Implementation" if f["r"] in FROM_CASE else "Repo", str(f["h"]))
        graph.add_node(head)
        if f.get("t_type") in KINDS:
            tail = (f["t_type"], str(f["t"]))
            graph.add_node(tail)
            graph.add_edge(head, tail, key=f["r"])
    return graph


def _picture(version: str, facts: list[dict]) -> str:
    head = "<h3>조회한 사실로 그린 그래프</h3>"
    graph = fact_graph(facts)
    if not graph:
        return head + '<p class="ck-muted">조회한 사실이 없습니다</p>'
    try:
        page = render_html(graph, f"{version}에서 조회한 사실")
    except ValueError:
        return head + '<p class="ck-muted">그릴 수 없는 이름이 있어 그래프를 만들지 않았어요. 위의 표를 보세요.</p>'
    # 선에 마우스를 올리면 나오는 관계 이름을 사람 말로 바꾸고, 틀에 맞게 높이를 줄인다
    page = re.sub(r'"title": "([A-Za-z0-9_]+)"', lambda m: f'"title": {json.dumps(_relation(m[1]))}', page)
    page = page.replace("height: 720px", "height: 380px").replace("</body>", FIT + "</body>")
    return head + (f'<iframe title="{version} 부분 그래프" sandbox="allow-scripts" loading="lazy" '
                   f'srcdoc="{escape(page)}"></iframe>')


def _side(results: Results, check_id: str, version: str) -> str:
    row = results.rows.get((check_id, version))
    start = f'<section class="ck-card"><h2>{VERSIONS[version]}</h2>'
    if row is None:
        return start + '<p class="ck-muted">이 문항의 결과가 아직 없습니다. 평가를 이어서 돌리면 나옵니다.</p></section>'
    marks = "".join(
        f'<tr><td>{label}</td><td class="ck-num">{"해당 없음" if (v := results.scores[check_id, version][k]) is None else f"{v:.2f}"}</td></tr>'
        for k, label in LABELS.items())
    found = row["found"]
    return "".join((
        start,
        f'<p class="ck-answer">{escape(str(row["answer"]))}</p>',
        f'<p class="ck-muted">멈춘 곳: {STOPPED.get(row["failure_stage"], "알 수 없음")}</p>',
        f"<h3>이 문항의 지표</h3><table><tbody>{marks}</tbody></table>",
        _table("조회한 사실", found["facts"], "조회한 사실이 없습니다"),
        _table("조건에 맞지 않아 뺀 것", found["rejected"], "뺀 것이 없습니다"),
        _picture(version, found["facts"]),
        "</section>",
    ))


def question_html(results: Results, check_id: str) -> str:
    """고른 문항의 질문, 기대 답, 두 그래프의 결과."""
    check = results.checks.get(check_id)
    if check is None:
        return '<p class="ck-muted">문항을 골라 주세요.</p>'
    names = check["expected_names"] or ["그래프에 근거가 없다고 답해야 함"]
    expected = "<br>".join(map(escape, names)) if len(names) > 4 else escape(", ".join(names))
    try:
        sides = "".join(_side(results, check_id, v) for v in VERSIONS)
    except Exception as err:  # noqa: BLE001 - 내부 사정은 화면에 내보내지 않는다
        log.error("결과 확인 화면을 그리지 못함: %s %s", check_id, type(err).__name__)
        sides = '<p class="ck-muted">이 문항의 결과를 읽지 못했어요. 평가 결과 파일을 확인해 주세요.</p>'
    return (f'<div class="ck-card ck-question"><p class="ck-muted">질문</p><p class="ck-answer">{escape(check["question"])}</p>'
            f'<p class="ck-muted">기대 답</p><p>{expected}</p></div><div class="ck-grid">{sides}</div>')


def _summary_html(results: Results) -> str:
    def cell(value: tuple | None) -> str:
        return "해당 없음" if not value or value[0] is None else f"{value[0]:.3f} ({value[1]})"

    tiles = "".join(
        f"<div><dt>{label}</dt><dd>" + " · ".join(f"{v} {cell(results.means[v].get(k))}" for v in VERSIONS) + "</dd></div>"
        for k, label in LABELS.items())
    return (f'<details class="ck-card" open><summary>전체 지표 평균</summary><p class="ck-muted">모델 {escape(results.model)} · '
            f'평가 시작 {escape(results.started)} · 괄호는 잰 문항 수</p><dl class="ck-means">{tiles}</dl></details>')


def build(data: Path, results_path: Path):
    """Gradio 화면을 만든다. 결과가 없거나 깨졌어도 화면은 만들어진다."""
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    import gradio as gr

    results, problem = None, ""
    if not results_path.exists():
        problem = "아직 평가 결과가 없습니다. 평가를 돌린 뒤 서버를 다시 켜 주세요."
    else:
        try:
            results = Results(data, results_path)
        except Exception as err:  # noqa: BLE001 - 결과 파일이 깨져도 둘러보기는 켜져야 한다
            log.error("평가 결과를 읽지 못함: %s", type(err).__name__)
            problem = "평가 결과를 읽지 못했어요. 결과 파일을 확인한 뒤 서버를 다시 켜 주세요."

    def html(value: str) -> gr.HTML:
        return gr.HTML(value, apply_default_css=False, padding=False)

    with gr.Blocks(title="결과 확인", analytics_enabled=False, fill_width=True) as screen:
        html('<div class="ck-head"><h1>결과 확인</h1><a href="/">← 둘러보기</a></div>')
        if results is None:
            html(f"<p>{problem}</p>")
            return screen
        html("<p>답을 읽고 <b>output/evaluation/checks.csv</b>의 verdict 칸에 맞음 · 일부 맞음 · 틀림을 적어 주세요. "
             "틀렸으면 cause 칸에 그래프 · 조회 · 결과 생성 가운데 하나를 적습니다. 이 화면은 읽기만 합니다.</p>")
        if results.stale:
            html('<p class="ck-card ck-warn">이 결과를 잰 뒤에 그래프나 코드가 바뀌었습니다. 답과 조회한 사실은 잰 때의 것이지만, '
                 "지표는 지금 그래프로 다시 계산해 평가 보고서와 다를 수 있습니다. 판정하기 전에 평가를 다시 돌리는 것이 좋습니다.</p>")
        html(_summary_html(results))
        choices = [(f"{i} · {c['question']}", i) for i, c in results.checks.items()]
        first = choices[0][1]
        picked = gr.Dropdown(choices, value=first, label="문항 고르기", filterable=False, elem_classes="ck-pick")
        body = html(question_html(results, first))
        picked.change(lambda i: question_html(results, i), picked, body, queue=False, api_visibility="private")
    return screen


def mount(app: FastAPI, data: Path, results: Path) -> FastAPI:
    """서버의 /check에 화면을 붙인다. 파일 올리기는 쓰지 않으므로 1바이트로 막는다."""
    screen = build(data, results)
    import gradio as gr

    theme = gr.themes.Base(
        primary_hue="teal", secondary_hue="teal", neutral_hue="slate",
        # 글자열로 주면 글꼴을 내려받지 않고 기기에 있는 것을 쓴다
        font=["Pretendard", "Noto Sans KR", "system-ui", "Malgun Gothic", "sans-serif"],
        font_mono=["JetBrains Mono", "Consolas", "monospace"],
    ).set(
        body_background_fill="#f6f8fb", body_background_fill_dark="#0b1424",
        block_background_fill="#ffffff", block_background_fill_dark="#12203a",
    )
    return gr.mount_gradio_app(app, screen, path=PATH, theme=theme, css=CSS, footer_links=[], show_error=False,
                               max_file_size=1, ssr_mode=False, pwa=False, mcp_server=False, enable_monitoring=False)
