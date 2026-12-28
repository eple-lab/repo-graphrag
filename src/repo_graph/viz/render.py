"""그래프를 화면에 넘길 데이터로 바꾸고, 외부 주소 없이 열리는 HTML로도 그린다.

하는 일
1. 노드 종류마다 색을 정하고, v1에서 새로 생긴 관계는 따로 표시한다.
2. 처음에 켜 둘 종류와, 한 곳에서만 쓰는 노드를 표시한다. 그리는 일은 web/static/graph.js가 한다.
3. 프로젝트와 기술을 눌렀을 때 보일 안내를 만든다.
4. HTML에 넣을 때 이름에 꺾쇠가 있으면 그리지 않는다. HTML에 섞여 실행되는 것을 막는다.
5. vis-network는 한 벌만 둔다. 파일로 저장하는 화면은 상대 경로로 부르고, 격리한 틀에 넣는 화면은 안에 담는다.

근거: docs/03-graph-schema.md 시각화 비교 조건, docs/01-prd.md 보안

이력
2026-12-28  eple  처음 작성 — pyvis 그리기
2026-12-28  eple  약한 연결 켜고 끄기, 안내 칸, 상세 화면 링크
2026-12-28  eple  pyvis 화면을 걷어 내고, 사이트와 HTML이 같은 스크립트와 데이터를 쓰게 함
2026-12-28  eple  문서 종류, 생성일, 안내 칸의 프로젝트 태그 추가
2026-12-29  eple  선을 눌렀을 때 보일 근거 추가
2026-12-29  eple  AI 모델 추가, 모델명과 쓰는 프로젝트를 나눠 보임
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from html import escape
from pathlib import Path
from urllib.parse import quote

import networkx as nx

from repo_graph.domain.schema import WEAK

STATIC = Path(__file__).parents[1] / "web" / "static"
VIS = STATIC / "vendor" / "vis-network.min.js"

COLORS = {
    "Repo": "#1f4e79", "Language": "#b0b7bf", "Library": "#8fb8de", "Tech": "#8fb8de",
    "Architecture": "#e07b39", "Domain": "#5b9a68", "Service": "#9467bd", "Metric": "#c44e52",
    "Deployment": "#d4a72c", "Database": "#2a9d8f", "Implementation": "#e07b39",
    "Feature": "#5b9a68", "File": "#b0b7bf", "Document": "#d4a72c", "Helper": "#b0b7bf",
    "DocKind": "#a1785c", "Model": "#d65f9e",
}
LABELS = {
    "Repo": "프로젝트", "Language": "언어", "Library": "라이브러리", "Tech": "기술", "Architecture": "아키텍처",
    "Domain": "도메인", "Service": "외부 서비스", "Metric": "평가지표", "Deployment": "배포", "Database": "DB",
    "Implementation": "구현 사례", "Feature": "기능", "File": "파일", "Document": "이유 문서", "Helper": "보조 도구",
    "DocKind": "문서·목업·PoC", "Model": "AI 모델",
}
# 관계 이름은 static/ask.js의 RELATION과 같게 둔다. 거기에 없는 라이브러리 관계는 여기서 정한다
RELATION = {
    "USES_TECH": "쓰는 기술", "HAS_ARCHITECTURE": "아키텍처", "IN_DOMAIN": "도메인", "INTEGRATES_WITH": "외부 서비스",
    "MEASURED_BY": "평가지표", "DEPLOYED_ON": "배포", "USES_DATABASE": "DB", "HAS_IMPLEMENTATION": "구현 사례",
    "IMPLEMENTS": "기능", "LOCATED_IN": "파일", "EXPLAINED_BY": "이유 문서", "uses_agent": "에이전트", "uses_3d": "3D",
    "main_language": "주요 언어", "USES_LANGUAGE": "언어", "USES_HELPER": "보조 도구", "DEPENDS_ON": "쓰는 라이브러리",
    "HAS_DOC": "있는 문서", "USES_MODEL": "쓰는 AI 모델",
}
NEW_RELATIONS = {"HAS_ARCHITECTURE", "IN_DOMAIN", "INTEGRATES_WITH", "MEASURED_BY", "DEPLOYED_ON", "USES_DATABASE",
                 "USES_MODEL"}


def short(kind: str, name: str) -> str:
    """파일과 문서는 저장소 이름을 뺀 마지막 두 조각만 적는다."""
    if kind in {"File", "Document"}:
        return "/".join(name.split("/")[1:][-2:])
    return name


def agent_word(info: dict) -> str:
    if info.get("uses_agent"):
        return "에이전트"
    if info.get("light_agent"):
        return "경량 에이전트"
    return "아님" if info.get("uses_agent") is False else "확인하지 않음"


def own_work(graph: nx.MultiDiGraph, repo: tuple[str, str]) -> list[str]:
    """프로젝트에 있는 목업과 PoC. 파일 이름으로 찾으므로 없을 때는 '없음'이라고 하지 않고 적지 않는다."""
    files = {tail[1]: names for _, tail, names in graph.out_edges(repo, data="files") if tail[0] == "DocKind"}
    return [f"{kind}: 파일 {len(files[kind])}개" for kind in ("목업·시안", "PoC") if kind in files]


def cards(graph: nx.MultiDiGraph, href: Callable[[str, str], str | None] = lambda kind, name: None) -> dict[str, dict]:
    """노드를 눌렀을 때 보일 안내. 쓰는 프로젝트는 잘라 내기 전 그래프에서 센다. chips는 태그로 보일 노드이고
    chips_title은 그 제목, names는 태그로 보일 모델명이다.
    href는 (종류, 이름)으로 만든 더 볼 곳의 주소, go는 그 단추의 글이다."""
    out = {}
    for (kind, name), info in graph.nodes(data=True):
        if kind == "Repo":
            out[f"{kind}:{name}"] = {"title": name, "href": href(kind, name), "go": "구현 상세 보기 (세부 그래프) →", "chips": [], "lines": [
                f"주요 언어: {info.get('main_language') or '알 수 없음'}",
                f"에이전트: {agent_word(info)}",
                f"3D: {'있음' if info.get('uses_3d') else '없음'}",
                *([f"저장소 생성일: {info['created']}"] if info.get("created") else []),
                *own_work(graph, (kind, name)),
                *(["팀 프로젝트"] if info.get("team") else [])]}
            continue
        used = sorted(graph.in_edges((kind, name), data="packages"))
        repos = sorted({head[1] for head, *_ in used if head[0] == "Repo"})
        if not repos:
            continue
        lines, names = [], []
        if kind == "Model":
            names = sorted({n for *_, exact in used for n in exact or []})
            lines = [f"만든 곳: {info['kind']}"]
        if kind == "Tech":
            packages = sorted({p for *_, names in used for p in names or []})
            if packages:
                lines = [f"패키지 이름: {', '.join(packages)}"]
        out[f"{kind}:{name}"] = {"title": name, "href": href(kind, name), "go": "파일 목록 보기 →", "lines": lines,
                                   "names": names, "chips_title": f"{'있는' if kind == 'DocKind' else '쓰는'} 프로젝트 {len(repos)}곳",
                                   "chips": [f"Repo:{repo}" for repo in repos]}
    return out


METHOD = {"code": "코드가 파일에서 찾음", "confirmed": "원문을 읽고 사람이 확인함", "proposed": "아직 확인받지 않은 값"}
NOT_A_FILE = "GitHub 언어 API"


def evidence(graph: nx.MultiDiGraph, edge: dict) -> dict:
    """관계를 어디서 알았는지. 파일이면 고정한 커밋의 GitHub 주소를 함께 준다. 조회 결과로 만든 그래프에는 없는 값이 있다."""
    source = edge.get("source")
    if not source:
        return {"repo": "", "method": "", "packages": [], "sources": []}
    home = graph.nodes.get(("Repo", source["repo"]), {}).get("url")
    link = lambda path: f"{home}/blob/{source['sha']}/{quote(path)}" if home and path != NOT_A_FILE else None
    return {"repo": source["repo"], "method": METHOD.get(edge.get("method"), ""), "packages": edge.get("packages", []),
            "sources": [{"path": path, "url": link(path)} for path in edge.get("files") or [source["path"]]]}


def graph_data(graph: nx.MultiDiGraph, *, toggles: dict[str, bool] | None = None, single: bool = False,
               cards: dict[str, dict] | None = None, note: str = "", spring: int = 90) -> dict:
    """graph.js가 그릴 데이터. toggles는 {종류: 처음에 켤지}이고, 그래프에 없는 종류는 뺀다.

    single이면 프로젝트 한 곳에서만 쓰는 노드를 처음에 감춘다.
    """
    nodes = []
    for kind, name in sorted(graph.nodes):
        users = {head for head in graph.predecessors((kind, name)) if head[0] == "Repo"}
        nodes.append({"id": f"{kind}:{name}", "kind": kind, "label": short(kind, name), "name": name,
                      "shared": kind in {"Repo", "Implementation"} or len(users) > 1})
    edges = [{"id": f"e{number}", "from": ":".join(head), "to": ":".join(tail), "title": RELATION.get(rel, "기타 관계"),
              "new": rel in NEW_RELATIONS, "weak": rel in WEAK, **evidence(graph, graph.edges[head, tail, rel])}
             for number, (head, tail, rel) in enumerate(sorted(graph.edges(keys=True)))]
    present = {kind for kind, _ in graph.nodes}
    ids = {node["id"] for node in nodes}
    return {
        "nodes": nodes, "edges": edges, "note": note, "spring": spring, "single": single,
        "kinds": {k: {"label": LABELS[k], "color": COLORS[k]} for k in COLORS if k in present},
        "toggles": {k: on for k, on in (toggles or {}).items() if k in present},
        "cards": {key: value for key, value in (cards or {}).items() if key in ids},
    }


def render_html(graph: nx.MultiDiGraph, title: str, spring: int = 90, *, toggle: bool = False,
                cards: dict[str, dict] | None = None, links: list[tuple[str, str]] | None = None,
                note: str = "", height: int = 660, lib: str | None = None) -> str:
    """HTML 문자열을 돌려준다. spring은 노드 사이 간격이며, 전후를 비교할 때는 같은 값을 쓴다. 이름에 꺾쇠가 있으면 ValueError를 낸다.

    toggle이면 약한 연결의 종류(언어, 보조 도구)를 꺼 둔 채로 넣는다. links는 위쪽에 둘 이동 링크(글, 주소),
    note는 그래프 위에 적을 말, lib는 vis-network를 부를 상대 경로다. lib가 없으면 HTML 안에 담는다.
    """
    if any(re.search(r"[<>]", name) for _, name in graph.nodes):
        raise ValueError("이름에 꺾쇠가 있는 노드는 그리지 않음")
    weak = {tail[0] for _, tail, rel in graph.edges(keys=True) if rel in WEAK} if toggle else set()
    data = graph_data(graph, toggles={k: False for k in COLORS if k in weak}, cards=cards, note=note,
                      spring=spring)
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    library = f'<script src="{escape(lib)}"></script>' if lib else f"<script>{VIS.read_text('utf-8')}</script>"
    style = (STATIC / "graph.css").read_text("utf-8")
    nav = "".join(f'<a href="{escape(href)}">{escape(text)}</a>' for text, href in links or [])
    return "\n".join([
        "<!doctype html>", '<html lang="ko">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">', f"<title>{escape(title)}</title>",
        f"<style>body{{margin:16px;background:#fff;color:#1c2733;font-family:system-ui,sans-serif}}"
        f"h1{{font-size:20px;margin:0 0 4px}}a{{color:#1f4e79}}\n{style}#mynetwork{{height:{int(height)}px}}</style>",
        "</head>", "<body>", f"<nav>{nav}</nav>" if nav else "", f"<h1>{escape(title)}</h1>", '<div id="graph"></div>',
        f'<script type="application/json" id="graph-data">{payload}</script>',
        library, f"<script>{(STATIC / 'graph.js').read_text('utf-8')}</script>", "</body>", "</html>", ""])
