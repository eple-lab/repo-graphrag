"""공개 GitHub 저장소의 언어, 의존성 이름, 구조 단서를 모아 JSON으로 저장한다.

하는 일
1. 허용 목록(repos.json)에 있는 저장소만 조회한다. 비공개와 fork는 거부한다.
2. 고정한 커밋의 파일 목록과 의존성 파일을 읽어 실행 의존성의 이름만 남긴다.
3. 문서 원문, 작성자, 이메일은 저장하지 않는다. LLM을 부르지 않는다.
4. 허용 목록의 hide에 맞는 경로는 저장하지 않는다. 파일 이름에 다른 사람의 아이디가 들어 있을 때 쓴다.
5. 하나라도 실패하면 아무 파일도 쓰지 않고 이유를 알린다.

근거: docs/03-graph-schema.md, docs/decisions/0002-public-repos-only.md, 0005

이력
2026-12-28  eple  처음 작성 — 저장소 수집
2026-12-28  eple  배포 후보를 찾을 단서(Pages 사용, 배포 설정 파일) 추가
2026-12-28  eple  적어 둔 근거 파일이 실제로 있는지 확인하도록 파일 경로 목록 추가
2026-12-28  eple  저장소 생성일과, 저장하지 않을 경로(hide) 추가
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
MAX_BYTES = 10_000_000
MAX_DEPTH = 3  # 저장소 맨 위에서 두 단계 폴더까지
NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")
SHA = re.compile(r"[0-9a-f]{40}")
PACKAGE = re.compile(r"(@[a-z0-9._~-]+/)?[a-z0-9._~-]{1,214}")
MANIFEST = re.compile(r"(^|/)(pyproject\.toml|package\.json|requirements[^/]*\.txt)$")
WORKFLOW = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")
DEPLOY_FILES = {"render.yaml", "vercel.json", "netlify.toml", "fly.toml"}
BINARY = re.compile(r"\.(png|jpe?g|gif|svg|webp|ico|mp[34]|wav|woff2?|ttf|otf|glb|pdf|zip)$", re.I)
SKIP_DIRS = {"node_modules", "dist", "build", "vendor", ".venv"}

Fetch = Callable[[str], bytes]


class CollectError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 수집 오류."""


def http_get(url: str) -> bytes:
    """GitHub에서 읽는다. 토큰은 API 주소에만 붙인다."""
    headers = {"User-Agent": "repo-snapshot-tool", "Accept": "*/*"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(API + "/"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as res:
            body = res.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as err:
        hint = " (조회 한도를 넘었을 수 있음)" if err.code in (403, 429) else ""
        raise CollectError(f"GitHub 응답 {err.code}{hint}") from None
    except (urllib.error.URLError, TimeoutError):
        raise CollectError("GitHub에 연결하지 못함") from None
    if len(body) > MAX_BYTES:
        raise CollectError("응답이 너무 큼")
    return body


def package_name(spec: str) -> str | None:
    """'langgraph[x]>=1.0; python_version>"3"' 같은 줄에서 패키지 이름만 꺼낸다."""
    name = re.split(r"[\s\[<>=!~;@(]", spec.strip(), maxsplit=1)[0].lower()
    return name if name and PACKAGE.fullmatch(name) else None


def parse_manifest(path: str, text: str) -> list[str]:
    """실행 의존성 이름을 돌려준다. 개발 의존성은 빼고, 형식이 깨졌으면 ValueError를 낸다."""
    if path.endswith(".toml"):
        specs = tomllib.loads(text).get("project", {}).get("dependencies", [])
    elif path.endswith(".json"):
        data = json.loads(text)
        deps = data.get("dependencies", {}) if isinstance(data, dict) else None
        if not isinstance(deps, dict):
            raise ValueError("dependencies 형식이 다름")
        return sorted({n for n in deps if PACKAGE.fullmatch(n)})
    else:
        if re.search(r"dev|test", path.rsplit("/", 1)[-1], re.I):
            return []
        specs = [line for line in text.splitlines() if line.strip() and line.strip()[0] not in "#-"]
    if not isinstance(specs, list) or not all(isinstance(s, str) for s in specs):
        raise ValueError("dependencies 형식이 다름")
    return sorted({n for n in map(package_name, specs) if n})


def wanted(path: str, pattern: re.Pattern[str]) -> bool:
    parts = path.split("/")
    return bool(pattern.search(path)) and len(parts) <= MAX_DEPTH and not SKIP_DIRS & set(parts)


def layout(paths: list[str]) -> dict:
    """아키텍처 후보를 찾을 때 쓸 구조 단서만 남긴다."""
    folders = {p.split("/")[2] for p in paths if p.startswith("src/") and p.count("/") >= 3}
    return {
        "root_index_html": "index.html" in paths,
        "notebooks": sorted(p for p in paths if p.endswith(".ipynb"))[:20],
        "src_folders": sorted(folders),
        "deploy_files": sorted(DEPLOY_FILES & set(paths)),
    }


def collect_one(owner: str, name: str, sha: str | None, fetch: Fetch, hide: str | None = None) -> dict:
    """저장소 하나를 조회한다. 공개 여부는 다른 내용을 읽기 전에 검사한다."""
    base = f"{API}/repos/{owner}/{name}"
    meta = json.loads(fetch(base))
    if meta.get("private") is not False or meta.get("visibility", "public") != "public":
        raise CollectError("공개 저장소가 아님")
    if meta.get("fork"):
        raise CollectError("fork 저장소는 다루지 않음")
    if meta.get("full_name", "").lower() != f"{owner}/{name}".lower():
        raise CollectError("요청한 저장소와 다른 저장소가 응답함")

    if sha is None:
        sha = json.loads(fetch(f"{base}/commits/{meta['default_branch']}"))["sha"]
    tree = json.loads(fetch(f"{base}/git/trees/{sha}?recursive=1"))
    if tree.get("truncated"):
        raise CollectError("파일 목록이 잘려서 일부만 받음")
    paths = [e["path"] for e in tree["tree"] if e["type"] == "blob"]

    def raw(path: str) -> str:
        return fetch(f"{RAW}/{owner}/{name}/{sha}/{urllib.request.quote(path)}").decode("utf-8")

    dependencies, problems = [], []
    for path in sorted(p for p in paths if wanted(p, MANIFEST)):
        try:
            names = parse_manifest(path, raw(path))
        except (ValueError, UnicodeDecodeError):
            problems.append(f"{path}: 의존성 파일을 읽지 못함")
            continue
        dependencies += [{"name": n, "path": path} for n in names]
    scheduled = [p for p in sorted(paths) if WORKFLOW.search(p) and re.search(r"^\s+schedule:\s*$", raw(p), re.M)]

    return {
        "repo": name,
        "url": f"https://github.com/{owner}/{name}",
        "sha": sha,
        "created_at": meta["created_at"],
        "languages": json.loads(fetch(f"{base}/languages")),
        "dependencies": dependencies,
        "layout": {**layout(paths), "scheduled_workflows": scheduled,
                   "has_pages": meta.get("has_pages") is True},
        "paths": sorted(p for p in paths if not BINARY.search(p) and not SKIP_DIRS & set(p.split("/"))
                        and not (hide and re.search(hide, p))),
        "problems": problems,
    }


def load_allowlist(path: Path) -> tuple[str, list[dict]]:
    data = json.loads(path.read_text("utf-8"))
    owner, repos = data["owner"], data["repos"]
    names = [r["name"] for r in repos]
    if not repos or not all(NAME.fullmatch(n) for n in [owner, *names]):
        raise CollectError("허용 목록이 비었거나 저장소 이름이 올바르지 않음")
    if len(set(names)) != len(names):
        raise CollectError("허용 목록에 같은 저장소가 두 번 있음")
    if any(r.get("sha") is not None and not SHA.fullmatch(r["sha"]) for r in repos):
        raise CollectError("sha는 40자리 커밋 번호여야 함")
    try:
        for item in repos:
            re.compile(item.get("hide") or "")
    except (re.error, TypeError):
        raise CollectError("hide는 올바른 정규식이어야 함") from None
    return owner, repos


def collect_all(owner: str, repos: list[dict], fetch: Fetch = http_get) -> list[dict]:
    """모두 성공했을 때만 결과를 돌려준다."""
    def run(item: dict) -> dict | str:
        try:
            return collect_one(owner, item["name"], item.get("sha"), fetch, item.get("hide"))
        except CollectError as err:
            return f"{item['name']}: {err}"
        except (KeyError, TypeError, ValueError):
            return f"{item['name']}: 응답 형식이 예상과 다름"

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, repos))
    errors = [r for r in results if isinstance(r, str)]
    if errors:
        raise CollectError("\n".join(errors))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="공개 GitHub 저장소의 언어와 의존성 이름을 모은다.")
    parser.add_argument("--repos", type=Path, default=Path("data/repos.json"), help="허용 목록")
    parser.add_argument("--out", type=Path, default=Path("data/snapshot"), help="저장할 폴더")
    args = parser.parse_args(argv)
    try:
        results = collect_all(*load_allowlist(args.repos))
    except (CollectError, OSError, KeyError, TypeError, ValueError) as err:
        reason = str(err) if isinstance(err, CollectError) else "허용 목록 파일을 읽지 못함"
        print(f"수집하지 못해 아무것도 저장하지 않았습니다.\n{reason}", file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    for item in results:
        text = json.dumps(item, ensure_ascii=False, indent=2) + "\n"
        (args.out / f"{item['repo']}.json").write_text(text, "utf-8", newline="\n")
        print(f"{item['repo']}  {item['sha'][:7]}  언어 {len(item['languages'])}  의존성 {len(item['dependencies'])}")
        for problem in item["problems"]:
            print(f"  확인 필요: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
