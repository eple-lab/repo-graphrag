"""저장소 스냅샷에서 그래프 v0·v1의 삼중항과 아키텍처 후보를 만든다.

하는 일
1. v0: 저장소-언어, 저장소-라이브러리 관계를 이름 그대로 만든다.
2. v1: 이름표(tech_names.json)로 기술 이름을 합치고, 언어와 보조 도구는 켜고 끌 수 있게 따로 된 관계로 넣는다.
3. 아키텍처, 도메인처럼 사람이 정하는 값은 profiles.json에서 읽는다. 확인받은 항목은 confirmed, 아니면 proposed로 적는다.
4. 값이 빈 항목은 '없음을 확인함'(absent)으로 남긴다. 적지 않은 항목은 '모름'이므로 부정 질문의 답에 쓰면 안 된다.
5. 노드마다 별칭을 붙인다. 별칭 하나가 두 노드를 가리키면 오류를 낸다.
6. 구현 사례(implementations.json)를 저장소 → 구현 → 파일·문서로 잇는 상세 층을 만든다. 없는 파일을 적으면 오류를 낸다.
7. 파일 이름을 문서 종류 사전(doc_kinds.json)에 대어, 저장소마다 어떤 문서·목업·PoC가 있는지 잇는다. 파일 하나는 한 종류에만 넣는다.
8. AI 모델은 계열(Claude, GPT 등)을 노드로 두고, 정확한 이름은 관계의 packages에 남긴다.
9. 이름표에 없는 패키지, 적은 값과 후보의 차이는 숨기지 않고 알린다. 네트워크와 LLM을 쓰지 않는다.

근거: docs/03-graph-schema.md, docs/decisions/0005-code-first-extraction.md, 0007, 0009, 0010, 0012, 0015

이력
2026-12-28  eple  처음 작성 — 관계 추출
2026-12-28  eple  도메인·서비스·평가지표·배포·DB 노드, 별칭, 없음 표시 추가
2026-12-28  eple  서비스 종류(클라우드 DB, 로그인 등)와 서비스 패키지 구분 추가
2026-12-28  eple  구현 사례 상세 층과 근거 파일 확인 추가
2026-12-28  eple  v1에도 언어와 보조 도구를 넣고, 기술 관계에 원래 패키지 이름을 남김
2026-12-28  eple  경량 에이전트, 팀 프로젝트, 원문에서 확인한 기술 추가
2026-12-28  eple  문서 종류(목업, PoC 포함)와 저장소 생성일 추가
2026-12-29  eple  설정 파일로 알아보는 기술(Hugo)과, 종류를 가르지 못한 문서 목록 추가
2026-12-29  eple  AI 모델 계열과 정확한 모델 이름 추가
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

AGENT = {"langgraph", "crewai", "autogen", "@langchain/langgraph"}
THREE_D = {"three", "@react-three/fiber", "open3d", "trimesh", "babylonjs"}
WEB_UI = {"react", "next", "vue", "svelte"}
WEB_SERVER = {"next", "express", "fastapi", "flask", "starlette"}
REALTIME = {"socket.io", "ws", "websockets"}
POSTGRES = {"pg", "psycopg", "psycopg2", "asyncpg", "@supabase/supabase-js"}
DEPLOY_NAMES = {"render.yaml": "Render", "vercel.json": "Vercel", "netlify.toml": "Netlify", "fly.toml": "Fly.io"}
OUTER_FOLDERS = {"adapters", "infra", "publishers", "sources", "llm"}

# profiles.json의 항목 → (관계, 노드 종류)
FIELDS = {
    "architecture": ("HAS_ARCHITECTURE", "Architecture"),
    "domain": ("IN_DOMAIN", "Domain"),
    "service": ("INTEGRATES_WITH", "Service"),
    "metric": ("MEASURED_BY", "Metric"),
    "deployment": ("DEPLOYED_ON", "Deployment"),
    "database": ("USES_DATABASE", "Database"),
}
FLAGS = ("uses_agent", "uses_3d")


class ExtractError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 추출 오류."""


def candidates(snap: dict, service_packages: dict[str, list[str]]) -> dict:
    """의존성과 폴더 구조로 짐작한 값이다. 사람이 확인하기 전에는 그래프에 넣지 않는다."""
    where: dict[str, str] = {}
    for dep in snap["dependencies"]:
        where.setdefault(dep["name"], dep["path"])
    found = lambda names: [f"{where[n]}: {n}" for n in sorted(names & where.keys())]
    lay, langs = snap["layout"], snap["languages"]
    arch: dict[str, list[str]] = {}
    if found(AGENT):
        arch["에이전트 워크플로"] = found(AGENT)
    if found(WEB_UI) and found(WEB_SERVER):
        arch["풀스택 웹"] = sorted(set(found(WEB_UI) + found(WEB_SERVER)))
    if found(REALTIME):
        arch["실시간 통신"] = found(REALTIME)
    if lay["scheduled_workflows"]:
        arch["예약 실행"] = lay["scheduled_workflows"]
    outer = OUTER_FOLDERS & set(lay["src_folders"])
    if "domain" in lay["src_folders"] and outer:
        arch["계층 분리"] = [f"src/*/{f}" for f in ["domain", *sorted(outer)]]
    if snap["repo"].endswith(".github.io"):
        arch["정적 사이트"] = ["저장소 이름"]
    elif lay["root_index_html"] and "JavaScript" in langs and not found(WEB_SERVER) and "Python" not in langs:
        arch["브라우저 전용 웹"] = ["index.html"]
    if lay["notebooks"] and not snap["dependencies"]:
        arch["노트북 파이프라인"] = lay["notebooks"][:3]
    deploy = {DEPLOY_NAMES[f]: [f] for f in lay["deploy_files"]}
    if lay["has_pages"]:
        deploy["GitHub Pages"] = ["저장소의 Pages 설정"]
    if lay["scheduled_workflows"]:
        deploy["GitHub Actions"] = lay["scheduled_workflows"]
    return {
        "architecture": arch,
        "deployment": deploy,
        "service": {s: found(set(p)) for s, p in service_packages.items() if found(set(p))},
        "database": {"PostgreSQL": found(POSTGRES)} if found(POSTGRES) else {},
        "uses_agent": found(AGENT),
        "uses_3d": found(THREE_D),
    }


def alias_table(tech_names: dict) -> tuple[dict[str, str], set[str]]:
    table: dict[str, str] = {}
    skip = {p for packages in tech_names["service"].values() for p in packages}
    if set(tech_names["skip"]) & skip:
        raise ExtractError("이름표에서 서비스와 보조 도구가 겹침")
    skip |= set(tech_names["skip"])
    for tech, packages in tech_names["tech"].items():
        for package in packages:
            if package in table or package in skip:
                raise ExtractError(f"이름표에 {package}가 두 번 있음")
            table[package] = tech
    return table, skip


def alias_index(nodes: list[dict]) -> dict[str, tuple[str, str]]:
    """별칭과 이름을 소문자로 바꿔 노드에 잇는다. 두 노드가 같은 말을 쓰면 오류다."""
    index: dict[str, tuple[str, str]] = {}
    for node in nodes:
        key = (node["type"], node["name"])
        for word in {node["name"].casefold(), *(a.casefold() for a in node["aliases"])}:
            if index.setdefault(word, key) != key:
                raise ExtractError(f"별칭 '{word}'가 {index[word][1]}와 {node['name']} 두 곳을 가리킴")
    return index


def node_list(graph_repos: list[dict], triples: list[dict], aliases: dict, table: dict[str, str],
              service_kinds: dict[str, str], model_makers: dict[str, str] | None = None) -> list[dict]:
    """그래프의 노드와 별칭 목록. 기술에는 합치기 전 패키지 이름도 별칭으로 넣는다."""
    keys = {("Repo", r["name"]) for r in graph_repos} | {(t["t_type"], t["t"]) for t in triples}
    nodes = []
    for kind, name in sorted(keys):
        words = set(aliases.get(kind, {}).get(name, []))
        if kind == "Tech":
            words |= {package for package, tech in table.items() if tech == name}
        node = {"type": kind, "name": name, "aliases": sorted(words - {name})}
        if kind == "Service":
            if name not in service_kinds:
                raise ExtractError(f"서비스 {name}의 종류가 없음")
            node["kind"] = service_kinds[name]
        if kind == "Model":
            if name not in (model_makers or {}):
                raise ExtractError(f"모델 {name}을(를) 만든 곳이 없음")
            node["kind"] = model_makers[name]
        nodes.append(node)
    alias_index(nodes)
    return nodes


def triple(snap: dict, rel: str, tail: str, tail_type: str, path: str, method: str) -> dict:
    source = {"repo": snap["repo"], "path": path, "sha": snap["sha"]}
    return {"h": snap["repo"], "h_type": "Repo", "r": rel, "t": tail, "t_type": tail_type,
            "source": source, "method": method}


def check_path(snap: dict, path: str) -> None:
    """적어 둔 근거 파일이 고정한 커밋에 실제로 있는지 본다."""
    if path not in snap["paths"]:
        raise ExtractError(f"{snap['repo']}: 근거 파일 {path}이(가) 저장소에 없음")


def created_day(snap: dict) -> str | None:
    """GitHub에 저장소를 만든 날. 한국 시간으로 적는다."""
    stamp = snap.get("created_at")
    return stamp and datetime.fromisoformat(stamp).astimezone(timezone(timedelta(hours=9))).date().isoformat()


def documents(paths: list[str], doc_kinds: dict) -> tuple[dict[str, list[str]], list[str]]:
    """파일을 이름으로 갈라 ({문서 종류: 파일들}, 어느 종류도 아닌 문서)를 돌려준다. 앞에 적은 종류가 먼저이고, 대표할 파일을 맨 앞에 둔다."""
    skip = re.compile(doc_kinds["skip"], re.I)
    rules = [(k["name"], re.compile(k["pattern"], re.I), re.compile(k.get("files", r"\.md$"), re.I), k.get("readme", False))
             for k in doc_kinds["kinds"]]
    is_readme = lambda path: path.rsplit("/", 1)[-1].lower() == "readme.md"
    found: dict[str, list[str]] = {}
    rest = []
    for path in paths:
        for name, pattern, files, readme in rules:
            if skip.search(path) and not (readme and is_readme(path)):
                continue
            if files.search(path) and pattern.search(path):
                found.setdefault(name, []).append(path)
                break
        else:
            if path.endswith(".md") and not skip.search(path):
                rest.append(path)
    kinds = {name: sorted(items, key=lambda p: (not is_readme(p), not p.endswith(".md"), p.count("/"), p))
             for name, items in sorted(found.items())}
    return kinds, rest


def implementation_layer(snaps: list[dict], data: dict, aliases: dict, method: str) -> dict:
    """저장소 안으로 들어가는 상세 층. 같은 기능을 만든 저장소들은 Feature에서 만난다."""
    by_repo = {s["repo"]: s for s in snaps}
    known, seen = set(data["features"]), set()
    triples: list[dict] = []
    nodes: dict[tuple[str, str], dict] = {}
    for item in data["implementations"]:
        repo, feature = item["repo"], item["feature"]
        if repo not in by_repo:
            raise ExtractError(f"구현 사례의 저장소 {repo}가 허용 목록에 없음")
        if feature not in known:
            raise ExtractError(f"{repo}: 목록에 없는 기능 {feature}")
        if (repo, feature) in seen:
            raise ExtractError(f"{repo}: {feature}가 두 번 있음")
        if not item["files"] or not item["summary"]:
            raise ExtractError(f"{repo}: {feature}에 파일이나 설명이 없음")
        seen.add((repo, feature))
        snap, name = by_repo[repo], f"{repo} · {feature}"
        first = item["files"][0]
        nodes["Implementation", name] = {
            "type": "Implementation", "name": name, "aliases": [], "summary": item["summary"],
            "limit": item["limit"], "first_choice": item["first_choice"]}
        nodes["Feature", feature] = {"type": "Feature", "name": feature,
                                     "aliases": sorted(aliases.get("Feature", {}).get(feature, []))}
        triples.append(triple(snap, "HAS_IMPLEMENTATION", name, "Implementation", first, method))
        links = [("IMPLEMENTS", feature, "Feature", first)]
        for rel, kind, paths in (("LOCATED_IN", "File", item["files"]), ("EXPLAINED_BY", "Document", item["docs"])):
            for path in paths:
                check_path(snap, path)
                key = f"{repo}/{path}"
                nodes[kind, key] = {"type": kind, "name": key, "aliases": [],
                                    "url": f"{snap['url']}/blob/{snap['sha']}/{quote(path)}"}
                links.append((rel, key, kind, path))
        for rel, tail, kind, path in links:
            triples.append(triple(snap, rel, tail, kind, path, method) | {"h": name, "h_type": "Implementation"})
    return {"nodes": [nodes[k] for k in sorted(nodes)], "triples": triples}


def extract(snaps: list[dict], tech_names: dict, profiles: dict, aliases: dict,
            implementations: dict, doc_kinds: dict | None = None) -> tuple[dict, dict, list[str]]:
    """(그래프, 후보, 알림)을 돌려준다. 같은 입력이면 항상 같은 결과가 나온다."""
    table, skip = alias_table(tech_names)
    confirmed = set(profiles["confirmed_fields"])
    v0, v1, repos, cands, notes = [], [], [], {}, []
    for snap in sorted(snaps, key=lambda s: s["repo"]):
        repo, langs = snap["repo"], snap["languages"]
        notes += [f"{repo}: {p}" for p in snap["problems"]]
        v0 += [triple(snap, "USES_LANGUAGE", lang, "Language", "GitHub 언어 API", "code") for lang in sorted(langs)]

        libraries: dict[str, str] = {}
        techs: dict[str, dict] = {}
        helpers: dict[str, str] = {}
        for dep in snap["dependencies"]:
            name, path = dep["name"], dep["path"]
            libraries.setdefault(name, path)
            if name in skip:
                if name in tech_names["skip"]:
                    helpers.setdefault(name, path)
                continue
            if name not in table:
                notes.append(f"{repo}: 이름표에 없는 패키지 {name}")
            tech = techs.setdefault(table.get(name, name), {"path": path, "packages": []})
            if name not in tech["packages"]:
                tech["packages"].append(name)
        # 의존성 파일에 적히지 않는 도구는 저장소 맨 위의 설정 파일로 알아본다. v0는 의존성만 보므로 넣지 않는다
        for tech, names in tech_names.get("files", {}).items():
            path = next((n for n in names if n in snap["paths"]), None)
            if path:
                techs.setdefault(tech, {"path": path, "packages": []})
        v0 += [triple(snap, "DEPENDS_ON", n, "Library", p, "code") for n, p in sorted(libraries.items())]
        v1 += [triple(snap, "USES_TECH", n, "Tech", d["path"], "code") | {"packages": sorted(d["packages"])} for n, d in sorted(techs.items())]
        v1 += [triple(snap, "USES_HELPER", n, "Helper", p, "code") for n, p in sorted(helpers.items())]
        v1 += [triple(snap, "USES_LANGUAGE", lang, "Language", "GitHub 언어 API", "code") for lang in sorted(langs)]

        docs, other_docs = documents(snap["paths"], doc_kinds) if doc_kinds else ({}, [])
        v1 += [triple(snap, "HAS_DOC", n, "DocKind", files[0], "code") | {"files": files} for n, files in docs.items()]

        node = {"name": repo, "url": snap["url"], "sha": snap["sha"], "created": created_day(snap), "other_docs": other_docs,
                "main_language": max(sorted(langs), key=langs.get) if langs else None,
                "uses_agent": None, "light_agent": None, "uses_3d": None, "team": False, "absent": []}
        cands[repo] = cand = candidates(snap, tech_names["service"])
        profile = profiles["repos"].get(repo)
        if profile is None:
            notes.append(f"{repo}: 사람이 정한 값이 없음")
        else:
            for field, (rel, kind) in FIELDS.items():
                values = profile.get(field)
                if values is None:
                    notes.append(f"{repo}: {field} 값을 적지 않아 '모름'으로 둠")
                    continue
                unknown = set(values) - set(profiles["vocabulary"].get(field, values))
                if unknown:
                    raise ExtractError(f"{repo}: {field} 목록에 없는 이름 {', '.join(sorted(unknown))}")
                for path in values.values():
                    check_path(snap, path)
                method = "confirmed" if field in confirmed else "proposed"
                v1 += [triple(snap, rel, name, kind, path, method) for name, path in values.items()]
                if not values:
                    node["absent"].append(kind)
                # 서비스는 패키지로 알 수 있는 것이 일부라, 후보가 빠졌을 때만 알린다
                differs = set(cand.get(field, values)) - set(values) if field == "service" else set(cand.get(field, values)) ^ set(values)
                if differs:
                    notes.append(f"{repo}: {field} 후보와 적은 값이 다름 ({', '.join(sorted(differs))})")
            # 의존성 파일이 없는 저장소의 기술은 사람이 원문을 보고 적는다. 확인받기 전에는 proposed로 남긴다
            for name, path in profile.get("tech", {}).items():
                check_path(snap, path)
                if name not in techs:
                    v1.append(triple(snap, "USES_TECH", name, "Tech", path, "confirmed" if "tech" in confirmed else "proposed") | {"packages": []})
            for name, item in profile.get("model", {}).items():
                check_path(snap, item["path"])
                if not item["names"]:
                    notes.append(f"{repo}: {name}의 모델명이 원문에 적혀 있지 않음")
                v1.append(triple(snap, "USES_MODEL", name, "Model", item["path"], "confirmed" if "model" in confirmed or item.get("confirmed") else "proposed")
                          | {"packages": item["names"]})
            if profile.get("model") == {}:
                node["absent"].append("Model")
            elif "model" not in profile and "model_makers" in profiles:
                notes.append(f"{repo}: model 값을 적지 않아 '모름'으로 둠")
            node["light_agent"], node["team"] = profile.get("light_agent"), profile.get("team", False)
            for flag in FLAGS:
                node[flag] = profile[flag]
                if bool(cand[flag]) and not profile[flag] and not profile.get("light_agent"):
                    notes.append(f"{repo}: {flag} 후보와 적은 값이 다름")
        repos.append(node)
    detail = implementation_layer(snaps, implementations, aliases,
                                  "confirmed" if "implementation" in confirmed else "proposed")
    waiting = [f for f in (*FIELDS, "implementation", *(["model"] if "model_makers" in profiles else [])) if f not in confirmed]
    if waiting:
        notes.append(f"아직 확인받지 않은 항목: {', '.join(waiting)}")
    plain = [{"name": r["name"], "url": r["url"], "sha": r["sha"]} for r in repos]
    graph = {
        "v0": {"repos": plain, "nodes": node_list(plain, v0, {"Repo": aliases.get("Repo", {})}, {}, {}), "triples": v0},
        "v1": {"repos": repos, "nodes": node_list(repos, v1, aliases, table, profiles["service_kinds"], profiles.get("model_makers")), "triples": v1,
               "detail": detail},
    }
    # 기본 층과 상세 층을 합쳐도 별칭이 한 노드만 가리켜야 한다. 구조와 기능의 이름이 같은 경우는 종류로 구분한다
    names = {n["name"] for n in graph["v1"]["nodes"]}
    alias_index(graph["v1"]["nodes"] + [n for n in detail["nodes"] if n["name"] not in names])
    return graph, cands, notes


def count(graph: dict) -> dict[str, int]:
    """노드와 관계를 종류별로 센다. 관계가 없는 저장소도 노드로 센다."""
    nodes = {(n["type"], n["name"]) for n in graph["nodes"]}
    result: dict[str, int] = {}
    for kind, _ in sorted(nodes):
        result[kind] = result.get(kind, 0) + 1
    result["노드"] = len(nodes)
    for t in graph["triples"]:
        result[t["r"]] = result.get(t["r"], 0) + 1
    result["관계"] = len(graph["triples"])
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="스냅샷에서 그래프 삼중항과 후보를 만든다.")
    parser.add_argument("--data", type=Path, default=Path("data"), help="입력과 출력이 있는 폴더")
    args = parser.parse_args(argv)
    try:
        read = lambda p: json.loads(p.read_text("utf-8"))
        allowlist = [r["name"] for r in read(args.data / "repos.json")["repos"]]
        snaps = [read(args.data / "snapshot" / f"{name}.json") for name in allowlist]
        graph, cands, notes = extract(snaps, read(args.data / "tech_names.json"), read(args.data / "profiles.json"),
                                      read(args.data / "aliases.json"),
                                      read(args.data / "implementations.json"), read(args.data / "doc_kinds.json"))
    except ExtractError as err:
        print(f"추출하지 못했습니다: {err}", file=sys.stderr)
        return 1
    except FileNotFoundError as err:
        print(f"추출하지 못했습니다: {Path(err.filename).name} 파일이 없음", file=sys.stderr)
        return 1
    except (KeyError, TypeError, ValueError):
        print("추출하지 못했습니다: 입력 파일 형식이 예상과 다름", file=sys.stderr)
        return 1
    for name, data in (("triples.json", graph), ("candidates.json", cands)):
        (args.data / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf-8", newline="\n")
    for version in ("v0", "v1"):
        print(version, "  ".join(f"{k} {n}" for k, n in count(graph[version]).items()))
    print("v1 상세", "  ".join(f"{k} {n}" for k, n in count(graph["v1"]["detail"]).items()))
    for note in notes:
        print(f"확인 필요: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
