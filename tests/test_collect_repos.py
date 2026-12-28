"""collect_repos.py를 네트워크 없이 확인한다. 거부해야 하는 경우를 함께 본다.

이력
2026-12-28  eple  처음 작성 — 저장소 수집 테스트
2026-12-28  eple  배포 단서 테스트 추가
2026-12-28  eple  경로 목록 테스트 추가
2026-12-28  eple  생성일과 저장하지 않을 경로 테스트 추가
"""

import json

import pytest

import collect_repos as c

SHA = "a" * 40


def fake(meta=None, files=None, truncated=False):
    """GitHub 응답을 흉내 낸다. 부른 주소를 calls에 남긴다."""
    files = files or {}
    info = {"private": False, "visibility": "public", "fork": False, "full_name": "me/demo", "default_branch": "main",
            "created_at": "2026-11-01T16:00:00Z"}
    info |= meta or {}
    calls = []

    def fetch(url):
        calls.append(url)
        if url.startswith(c.RAW):
            return files[url.split(f"/{SHA}/")[1]].encode()
        if "/git/trees/" in url:
            tree = [{"path": p, "type": "blob"} for p in files]
            return json.dumps({"tree": tree, "truncated": truncated}).encode()
        if "/commits/" in url:
            return json.dumps({"sha": SHA}).encode()
        if url.endswith("/languages"):
            return b'{"Python": 10}'
        return json.dumps(info).encode()

    fetch.calls = calls
    return fetch


def test_collects_runtime_dependencies_only():
    files = {
        "pyproject.toml": '[project]\ndependencies=["LangGraph[x]>=1; python_version>\'3\'"]\n[dependency-groups]\ndev=["pytest"]',
        "web/package.json": '{"dependencies":{"react":"1"},"devDependencies":{"vite":"1"}}',
        "requirements-dev.txt": "ruff",
        "node_modules/x/package.json": '{"dependencies":{"bad":"1"}}',
    }
    got = c.collect_one("me", "demo", SHA, fake(files=files))
    assert got["dependencies"] == [{"name": "langgraph", "path": "pyproject.toml"}, {"name": "react", "path": "web/package.json"}]


@pytest.mark.parametrize("meta", [{"private": True}, {"private": None}, {"visibility": "internal"}, {"fork": True}, {"full_name": "me/other"}])
def test_rejects_before_reading_contents(meta):
    fetch = fake(meta=meta, files={"package.json": "{}"})
    with pytest.raises(c.CollectError):
        c.collect_one("me", "demo", SHA, fetch)
    assert len(fetch.calls) == 1


def test_truncated_tree_is_an_error():
    with pytest.raises(c.CollectError):
        c.collect_one("me", "demo", SHA, fake(truncated=True))


@pytest.mark.parametrize("path,text", [("pyproject.toml", "[project"), ("package.json", "{"), ("package.json", '{"dependencies":[]}'), ("package.json", "[]"), ("pyproject.toml", '[project]\ndependencies="x"')])
def test_broken_manifest_is_reported(path, text):
    got = c.collect_one("me", "demo", SHA, fake(files={path: text}))
    assert got["dependencies"] == [] and got["problems"] == [f"{path}: 의존성 파일을 읽지 못함"]


def test_schedule_is_found_only_when_declared():
    files = {".github/workflows/a.yml": "on:\n  schedule:\n    - cron: '1 1 * * *'", ".github/workflows/b.yml": "on: push\n# schedule:"}
    assert c.collect_one("me", "demo", SHA, fake(files=files))["layout"]["scheduled_workflows"] == [".github/workflows/a.yml"]


def test_deploy_clues():
    got = c.collect_one("me", "demo", SHA, fake(meta={"has_pages": True}, files={"render.yaml": "x", "docs/vercel.json": "x"}))
    assert got["layout"]["has_pages"] is True and got["layout"]["deploy_files"] == ["render.yaml"]


def test_paths_skip_binary_files():
    got = c.collect_one("me", "demo", SHA, fake(files={"a.py": "", "b.PNG": "", "node_modules/c.js": ""}))
    assert got["paths"] == ["a.py"]


def test_created_date_and_hidden_paths():
    files = {"docs/review-someone.md": "", "docs/review.md": ""}
    got = c.collect_one("me", "demo", SHA, fake(files=files), r"^docs/review-[^/]+\.md$")
    assert got["paths"] == ["docs/review.md"] and got["created_at"] == "2026-11-01T16:00:00Z"


def test_strange_package_names_are_dropped():
    assert c.package_name("<script>alert(1)</script>") is None
    assert c.package_name("") is None
    assert c.package_name("a" * 300) is None


@pytest.mark.parametrize("data", [
    {"owner": "me", "repos": []},
    {"owner": "me", "repos": [{"name": "../secret"}]},
    {"owner": "me", "repos": [{"name": "a"}, {"name": "a"}]},
    {"owner": "me", "repos": [{"name": "a", "sha": "main"}]},
    {"owner": "me", "repos": [{"name": "a", "hide": "("}]},
    {"owner": "me", "repos": [{"name": "a", "hide": ["x"]}]},
])
def test_bad_allowlist(tmp_path, data):
    path = tmp_path / "repos.json"
    path.write_text(json.dumps(data), "utf-8")
    with pytest.raises(c.CollectError):
        c.load_allowlist(path)


def test_one_failure_writes_nothing(tmp_path, monkeypatch, capsys):
    allow = tmp_path / "repos.json"
    allow.write_text(json.dumps({"owner": "me", "repos": [{"name": "demo", "sha": SHA}, {"name": "hidden", "sha": SHA}]}), "utf-8")
    monkeypatch.setattr(c.collect_all, "__defaults__", (fake(),))
    assert c.main(["--repos", str(allow), "--out", str(tmp_path / "out")]) == 1
    assert not (tmp_path / "out").exists()
    assert "hidden" in capsys.readouterr().err


def test_token_goes_only_to_the_api(monkeypatch):
    seen = []

    class Res:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return b"{}"

    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setattr(c.urllib.request, "urlopen", lambda req, timeout: seen.append(req) or Res())
    c.http_get(c.API + "/repos/me/demo")
    c.http_get(c.RAW + "/me/demo/x")
    assert [r.has_header("Authorization") for r in seen] == [True, False]
