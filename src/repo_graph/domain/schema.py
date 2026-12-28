"""그래프에 쓸 수 있는 노드와 관계를 정하고, 데이터가 이를 지키는지 검사한다.

하는 일
1. 관계마다 출발·도착 노드의 종류를 정한다.
2. 어긋난 삼중항, 노드 목록에 없는 이름, 출처가 없는 삼중항을 찾는다.
3. 외부 라이브러리를 모른다.

근거: docs/03-graph-schema.md

이력
2026-12-28  eple  처음 작성 — 스키마 정의와 검사
2026-12-28  eple  v1에 언어와 보조 도구, 약한 연결 표시 추가
2026-12-28  eple  v1에 문서 종류 추가
2026-12-29  eple  v1에 AI 모델 추가
"""

from __future__ import annotations

V0 = {
    "USES_LANGUAGE": ("Repo", "Language"),
    "DEPENDS_ON": ("Repo", "Library"),
}
V1 = {
    "USES_TECH": ("Repo", "Tech"),
    "USES_MODEL": ("Repo", "Model"),
    "HAS_ARCHITECTURE": ("Repo", "Architecture"),
    "IN_DOMAIN": ("Repo", "Domain"),
    "INTEGRATES_WITH": ("Repo", "Service"),
    "MEASURED_BY": ("Repo", "Metric"),
    "DEPLOYED_ON": ("Repo", "Deployment"),
    "USES_DATABASE": ("Repo", "Database"),
    "USES_LANGUAGE": ("Repo", "Language"),
    "USES_HELPER": ("Repo", "Helper"),
    "HAS_DOC": ("Repo", "DocKind"),
}
# 너무 흔해서 뜻이 약한 연결. 화면에서는 켜고 끄고, 두 프로젝트를 이을 때는 직접 고른 경우에만 쓴다
WEAK = {"USES_LANGUAGE", "USES_HELPER", "HAS_DOC"}
DETAIL = {
    "HAS_IMPLEMENTATION": ("Repo", "Implementation"),
    "IMPLEMENTS": ("Implementation", "Feature"),
    "LOCATED_IN": ("Implementation", "File"),
    "EXPLAINED_BY": ("Implementation", "Document"),
}
SCHEMAS = {"v0": V0, "v1": V1}


class SchemaError(ValueError):
    """데이터가 스키마와 맞지 않을 때 낸다."""


def check(triples: list[dict], nodes: list[dict], allowed: dict[str, tuple[str, str]]) -> None:
    """문제를 모두 모아 한 번에 알린다."""
    known = {(n["type"], n["name"]) for n in nodes}
    problems = []
    for t in triples:
        label = f"{t['h']} -{t['r']}-> {t['t']}"
        if allowed.get(t["r"]) != (t["h_type"], t["t_type"]):
            problems.append(f"{label}: 허용하지 않은 관계")
        elif not {(t["h_type"], t["h"]), (t["t_type"], t["t"])} <= known:
            problems.append(f"{label}: 노드 목록에 없는 이름")
        elif not (t.get("source") or {}).get("path"):
            problems.append(f"{label}: 출처 없음")
    if problems:
        raise SchemaError("\n".join(problems))
