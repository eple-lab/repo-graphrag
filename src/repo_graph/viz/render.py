"""그래프를 외부 주소 없이 열리는 인터랙티브 HTML로 그린다.

하는 일
1. 노드 종류마다 색을 정하고, v1에서 새로 생긴 관계는 굵은 색 선으로 그린다.
2. 배치 시드와 화면 크기를 고정해 전후를 같은 조건으로 그린다.
3. 이름에 꺾쇠가 있으면 그리지 않는다. HTML에 섞여 실행되는 것을 막는다.
4. pyvis가 넣는 바깥 주소(CDN)를 지운다.
5. 요청하면 약한 연결(언어, 보조 도구)을 꺼 둔 채 넣고, 안내 칸과 이동 링크를 붙인다.

근거: docs/03-graph-schema.md 시각화 비교 조건, docs/01-prd.md 보안

이력
2026-12-28  eple  처음 작성 — pyvis 그리기
2026-12-28  eple  약한 연결 켜고 끄기, 안내 칸, 상세 화면 링크
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import networkx as nx
from pyvis.network import Network

from repo_graph.domain.schema import WEAK

COLORS = {
    "Repo": "#1f4e79", "Language": "#b0b7bf", "Library": "#8fb8de", "Tech": "#8fb8de",
    "Architecture": "#e07b39", "Domain": "#5b9a68", "Service": "#9467bd", "Metric": "#c44e52",
    "Deployment": "#d4a72c", "Database": "#2a9d8f", "Implementation": "#e07b39",
    "Feature": "#5b9a68", "File": "#b0b7bf", "Document": "#d4a72c", "Helper": "#b0b7bf",
}
LABELS = {
    "Repo": "프로젝트", "Language": "언어", "Library": "라이브러리", "Tech": "기술", "Architecture": "아키텍처",
    "Domain": "도메인", "Service": "외부 서비스", "Metric": "평가지표", "Deployment": "배포", "Database": "DB",
    "Implementation": "구현 사례", "Feature": "기능", "File": "파일", "Document": "이유 문서", "Helper": "보조 도구",
}
NEW_RELATIONS = {"HAS_ARCHITECTURE", "IN_DOMAIN", "INTEGRATES_WITH", "MEASURED_BY", "DEPLOYED_ON", "USES_DATABASE"}
OPTIONS = {
    "layout": {"randomSeed": 7, "improvedLayout": True},
    "physics": {"solver": "forceAtlas2Based", "forceAtlas2Based": {"springLength": 90, "avoidOverlap": 0.4},
                "stabilization": {"iterations": 300}},
    "interaction": {"hover": True, "keyboard": False, "navigationButtons": True},
    "edges": {"smooth": False, "arrows": {"to": {"scaleFactor": 0.5}}},
}

STYLE = (
    "body{font-family:system-ui,sans-serif;margin:16px;color:#1c2733}h1{font-size:20px;margin:0 0 4px}"
    "nav{display:flex;flex-wrap:wrap;gap:4px 14px;margin-bottom:8px;font-size:14px}a{color:#1f4e79}"
    ".bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;min-height:30px}"
    ".bar label{cursor:pointer}.bar button,#card button{font:inherit;font-size:13px;padding:2px 8px;cursor:pointer;"
    "background:#fff;color:#1c2733;border:1px solid #aab4be;border-radius:6px}"
    "ul.legend{list-style:none;display:flex;flex-wrap:wrap;gap:4px 14px;padding:0;margin:8px 0;font-size:14px}"
    ".legend li[hidden],#card[hidden],#card a[hidden]{display:none}"
    ".legend i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:5px}"
    ".legend i.diamond{border-radius:0;transform:rotate(45deg) scale(.8)}"
    ".legend b.new{display:inline-block;width:22px;height:3px;background:#e07b39;margin:0 5px 4px 0}"
    "#card{position:fixed;right:28px;top:140px;width:250px;max-height:60vh;overflow:auto;box-sizing:border-box;z-index:20;"
    "background:#fff;border:1px solid #aab4be;border-radius:8px;box-shadow:0 4px 14px rgba(0,0,0,.15);padding:12px 14px;"
    "font-size:14px;overflow-wrap:anywhere}#card h2{font-size:16px;margin:0 0 6px}#card p{margin:3px 0}"
    "#card a{display:block;margin:8px 0}"
    "@media (max-width:600px){#card{left:8px;right:8px;top:auto;bottom:8px;width:auto}}"
)
CARD = ('<aside id="card" aria-live="polite" hidden><h2></h2><div></div><a href="#">구현 사례 보기</a>'
        '<button type="button">닫기</button></aside>')
SCRIPT = Path(__file__).with_name("graph.js")


def _mark(kind: str) -> str:
    """범례의 점. 보조 도구는 그래프와 같은 마름모로 적는다."""
    shape = ' class="diamond"' if kind == "Helper" else ""
    return f'<i{shape} style="background:{COLORS[kind]}"></i>'


def short(kind: str, name: str) -> str:
    """파일과 문서는 저장소 이름을 뺀 마지막 두 조각만 적는다."""
    if kind in {"File", "Document"}:
        return "/".join(name.split("/")[1:][-2:])
    return name


def render_html(graph: nx.MultiDiGraph, title: str, spring: int = 90, *, toggle: bool = False,
                cards: dict[str, dict] | None = None, links: list[tuple[str, str | None]] | None = None,
                note: str = "") -> str:
    """HTML 문자열을 돌려준다. spring은 노드 사이 간격이며, 전후를 비교할 때는 같은 값을 쓴다. 이름에 꺾쇠가 있으면 ValueError를 낸다.

    toggle이면 약한 연결과 그 끝의 노드를 꺼 둔 채로 넣는다. cards는 노드를 눌렀을 때 보일 안내(title, lines, href),
    links는 위쪽에 둘 이동 링크(글, 주소. 주소가 없으면 지금 화면), note는 그래프 위에 적을 말이다.
    """
    net = Network(height="680px" if links else "720px",  # 상세 화면은 위에 링크 줄이 있어 낮춘다
                   width="100%", directed=True, cdn_resources="in_line")
    weak_edges = [e for e in sorted(graph.edges(keys=True)) if toggle and e[2] in WEAK]
    weak_nodes = {tail for _, tail, _ in weak_edges}
    weak = {"nodes": [], "edges": []}
    for kind, name in sorted(graph.nodes):
        if re.search(r"[<>]", name):
            raise ValueError("이름에 꺾쇠가 있는 노드는 그리지 않음")
        big = kind in {"Repo", "Implementation"}
        shape = "box" if big else "diamond" if kind == "Helper" else "dot"
        style = {"label": short(kind, name), "title": f"{LABELS[kind]}: {name}", "color": COLORS[kind], "shape": shape,
                 "size": 14, "font": {"color": "#ffffff" if big else "#1c2733", "size": 15}}
        if (kind, name) in weak_nodes:
            weak["nodes"].append({"id": f"{kind}:{name}", "kind": kind, **style, "size": 10})
        else:
            net.add_node(f"{kind}:{name}", **style)
    for number, (head, tail, rel) in enumerate(weak_edges):
        weak["edges"].append({"id": f"weak{number}", "from": ":".join(head), "to": ":".join(tail), "title": rel,
                              "color": "#c5cbd2", "width": 0.7, "arrows": "to"})
    for head, tail, rel in sorted(graph.edges(keys=True)):
        if (head, tail, rel) in weak_edges:
            continue
        new = rel in NEW_RELATIONS
        net.add_edge(":".join(head), ":".join(tail), title=rel, color="#e07b39" if new else "#aab4be", width=3 if new else 1)
    options = json.loads(json.dumps(OPTIONS))
    options["physics"]["forceAtlas2Based"] |= {"springLength": spring, "avoidOverlap": 1 if spring > 90 else 0.4}
    net.set_options(json.dumps(options))
    html = net.generate_html(notebook=False)
    html = re.sub(r"<link\b[^>]*https?://[^>]*?/?>", "", html)
    html = re.sub(r"<script\b[^>]*src=[\"']https?://[^>]*>\s*</script>", "", html)
    html = re.sub(r"<center>\s*<h1></h1>\s*</center>", "", html)
    shown = [node for node in graph.nodes if node not in weak_nodes]
    kinds = [k for k in COLORS if any(kind == k for kind, _ in shown)]
    legend = "".join(f'<li>{_mark(k)}{LABELS[k]}</li>' for k in kinds)
    weak_kinds = [k for k in COLORS if any(kind == k for kind, _ in weak_nodes)]
    legend += "".join(f'<li data-legend="{k}" hidden>{_mark(k)}{LABELS[k]}</li>' for k in weak_kinds)
    if any(rel in NEW_RELATIONS for *_, rel in graph.edges(keys=True)):
        legend += '<li><b class="new"></b>새로 더한 관계</li>'
    nav = "".join(f'<a href="{escape(href)}">{escape(text)}</a>' if href else f'<b aria-current="page">{escape(text)}</b>'
                  for text, href in links or [])
    switches = "".join(f'<label><input type="checkbox" data-kind="{k}" autocomplete="off" disabled> {LABELS[k]} 보기</label>'
                       for k in weak_kinds)
    projects = "".join(f'<button type="button" data-node="{escape(key)}">{escape(cards[key]["title"])}</button>'
                       for key in sorted(cards or {}) if key.startswith("Repo:"))
    if projects:
        projects = f"<span>프로젝트 안내:</span>{projects}"
    head = (f"<style>{STYLE}</style>" + (f"<nav>{nav}</nav>" if nav else "")
            + f"<h1>{escape(title)}</h1>"
            f'<div class="bar"><span>노드 <span id="node-count">{len(shown)}</span>개 · '
            f'관계 <span id="edge-count">{graph.number_of_edges() - len(weak_edges)}</span>개</span>{switches}{projects}</div>'
            f'<ul class="legend">{legend}</ul>' + (f"<p>{escape(note)}</p>" if note else ""))
    tail = ""
    if toggle or cards or links:
        payload = json.dumps({"weak": weak, "cards": cards or {}, "fit": bool(links)}, ensure_ascii=False).replace("<", "\\u003c")
        tail = (CARD if cards else "") + (
            f'<script type="application/json" id="extra">{payload}</script>'
            f"<script>{SCRIPT.read_text('utf-8')}</script>")
    html = html.replace("<head>", f'<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)}</title>', 1)
    html = html.replace("<body>", "<body>" + head, 1)
    before, mark, after = html.rpartition("</body>")
    return before + tail + mark + after
