"""그래프를 외부 주소 없이 열리는 인터랙티브 HTML로 그린다.

하는 일
1. 노드 종류마다 색을 정하고, v1에서 새로 생긴 관계는 굵은 색 선으로 그린다.
2. 배치 시드와 화면 크기를 고정해 전후를 같은 조건으로 그린다.
3. 이름에 꺾쇠가 있으면 그리지 않는다. HTML에 섞여 실행되는 것을 막는다.
4. pyvis가 넣는 바깥 주소(CDN)를 지운다.

근거: docs/03-graph-schema.md 시각화 비교 조건, docs/01-prd.md 보안

이력
2026-12-28  eple  처음 작성 — pyvis 그리기
"""

from __future__ import annotations

import json
import re
from html import escape

import networkx as nx
from pyvis.network import Network

COLORS = {
    "Repo": "#1f4e79", "Language": "#b0b7bf", "Library": "#8fb8de", "Tech": "#8fb8de",
    "Architecture": "#e07b39", "Domain": "#5b9a68", "Service": "#9467bd", "Metric": "#c44e52",
    "Deployment": "#d4a72c", "Database": "#2a9d8f", "Implementation": "#e07b39",
    "Feature": "#5b9a68", "File": "#b0b7bf", "Document": "#d4a72c",
}
LABELS = {
    "Repo": "프로젝트", "Language": "언어", "Library": "라이브러리", "Tech": "기술", "Architecture": "아키텍처",
    "Domain": "도메인", "Service": "외부 서비스", "Metric": "평가지표", "Deployment": "배포", "Database": "DB",
    "Implementation": "구현 사례", "Feature": "기능", "File": "파일", "Document": "이유 문서",
}
NEW_RELATIONS = {"HAS_ARCHITECTURE", "IN_DOMAIN", "INTEGRATES_WITH", "MEASURED_BY", "DEPLOYED_ON", "USES_DATABASE"}
OPTIONS = {
    "layout": {"randomSeed": 7, "improvedLayout": True},
    "physics": {"solver": "forceAtlas2Based", "forceAtlas2Based": {"springLength": 90, "avoidOverlap": 0.4},
                "stabilization": {"iterations": 300}},
    "interaction": {"hover": True, "keyboard": False, "navigationButtons": True},
    "edges": {"smooth": False, "arrows": {"to": {"scaleFactor": 0.5}}},
}


def short(kind: str, name: str) -> str:
    """파일과 문서는 저장소 이름을 뺀 마지막 두 조각만 적는다."""
    if kind in {"File", "Document"}:
        return "/".join(name.split("/")[1:][-2:])
    return name


def render_html(graph: nx.MultiDiGraph, title: str, spring: int = 90) -> str:
    """HTML 문자열을 돌려준다. spring은 노드 사이 간격이며, 전후를 비교할 때는 같은 값을 쓴다. 이름에 꺾쇠가 있으면 ValueError를 낸다."""
    net = Network(height="720px", width="100%", directed=True, cdn_resources="in_line")
    for kind, name in sorted(graph.nodes):
        if re.search(r"[<>]", name):
            raise ValueError("이름에 꺾쇠가 있는 노드는 그리지 않음")
        big = kind in {"Repo", "Implementation"}
        net.add_node(f"{kind}:{name}", label=short(kind, name), title=f"{LABELS[kind]}: {name}",
                     color=COLORS[kind], shape="box" if big else "dot", size=14,
                     font={"color": "#ffffff" if big else "#1c2733", "size": 15})
    for head, tail, rel in sorted(graph.edges(keys=True)):
        new = rel in NEW_RELATIONS
        net.add_edge(":".join(head), ":".join(tail), title=rel, color="#e07b39" if new else "#aab4be", width=3 if new else 1)
    options = json.loads(json.dumps(OPTIONS))
    options["physics"]["forceAtlas2Based"] |= {"springLength": spring, "avoidOverlap": 1 if spring > 90 else 0.4}
    net.set_options(json.dumps(options))
    html = net.generate_html(notebook=False)
    html = re.sub(r"<link\b[^>]*https?://[^>]*?/?>", "", html)
    html = re.sub(r"<script\b[^>]*src=[\"']https?://[^>]*>\s*</script>", "", html)
    html = re.sub(r"<center>\s*<h1></h1>\s*</center>", "", html)
    kinds = [k for k in COLORS if any(kind == k for kind, _ in graph.nodes)]
    legend = "".join(f'<li><i style="background:{COLORS[k]}"></i>{LABELS[k]}</li>' for k in kinds)
    if any(rel in NEW_RELATIONS for *_, rel in graph.edges(keys=True)):
        legend += '<li><b class="new"></b>새로 더한 관계</li>'
    head = (f"<style>body{{font-family:system-ui,sans-serif;margin:16px;color:#1c2733}}h1{{font-size:20px;margin:0 0 4px}}"
            "ul.legend{list-style:none;display:flex;flex-wrap:wrap;gap:4px 14px;padding:0;margin:8px 0;font-size:14px}"
            ".legend i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:5px}"
            ".legend b.new{display:inline-block;width:22px;height:3px;background:#e07b39;margin:0 5px 4px 0}</style>"
            f"<h1>{escape(title)}</h1><div>노드 {graph.number_of_nodes()}개 · 관계 {graph.number_of_edges()}개</div>"
            f'<ul class="legend">{legend}</ul>')
    html = html.replace("<head>", f'<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)}</title>', 1)
    return html.replace("<body>", "<body>" + head, 1)
