"""결과 확인 화면(/check)을 확인한다. 결과가 없거나 깨졌을 때, 껐을 때, 이상한 글이 섞였을 때도 본다.

이력
2026-12-29  eple  v1에만 있는 문항 테스트
2026-12-28  eple  처음 작성 — 결과 확인 화면 테스트
"""

import json
import os
import re
import subprocess
import sys
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from repo_graph.evaluation.runner import fingerprint
from repo_graph.viz.render import graph_data
from repo_graph.web.check import RELATION, STOPPED, Results, fact_graph, question_html
from repo_graph.web.server import STATIC, create_app

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "triples.json"
ATTACK = '<script>window.hacked=1</script><img src=x onerror="hacked=2">'
SOURCE = {"repo": "cue-route", "path": "pyproject.toml", "sha": "abc"}


def row(version="v1", **changes):
    fact = {"h": "cue-route", "r": "USES_TECH", "t": "React", "t_type": "Tech", "source": SOURCE}
    found = {"names": ["cue-route"], "facts": [fact], "rejected": [], "unknown": [], "paths": []}
    plan = {"goal": "repos", "repos": [], "relations": ["USES_TECH"], "conditions": [], "flags": [], "feature": None}
    return {"id": "C-01", "graph": version, "answer": "cue-route입니다.", "names": ["cue-route"], "model_names": ["cue-route"],
            "failure_stage": None, "plan": plan, "found": found} | changes


def save(folder, text):
    path = folder / "results.json"
    path.write_text(text, "utf-8")
    return path


def saved(folder, *rows):
    return save(folder, json.dumps({"model": "fake", "started": "2026-12-28 00:00", "rows": list(rows)}, ensure_ascii=False))


def open_screen(results):
    client = TestClient(create_app(DATA, results=results))
    page = client.get("/check")
    assert page.status_code == 200
    components = client.get("/check/config").json()["components"]
    text = "".join(str(c["props"].get("value", "")) for c in components if c["type"] == "html")
    return client, components, text


def test_screen_opens_with_the_saved_results():
    client, components, text = open_screen(ROOT / "output" / "evaluation" / "results.json")
    assert "전체 지표 평균" in text and "checks.csv" in text and "v0 ·" in text and "v1 ·" in text
    assert [c["type"] for c in components].count("dropdown") == 1
    assert client.get("/api/graph").json()["check"] is True


def test_screen_is_read_only_and_has_no_key_field(tmp_path):
    client, components, _ = open_screen(saved(tmp_path, row("v0"), row()))
    assert {c["type"] for c in components} <= {"html", "dropdown", "form", "column", "row"}
    # 화면을 거치지 않고 파일을 올리거나 서버의 파일을 꺼낼 수 없어야 한다
    assert client.post("/check/gradio_api/upload", files={"files": ("a.txt", b"too long")}).status_code == 413
    assert client.get(f"/check/gradio_api/file={(ROOT / 'pyproject.toml').as_posix()}").status_code in (403, 404)


def test_headers(tmp_path):
    client, _, _ = open_screen(saved(tmp_path, row()))
    headers = client.get("/check").headers
    assert headers["x-content-type-options"] == "nosniff" and headers["referrer-policy"] == "no-referrer"
    assert "content-security-policy" not in headers
    assert "content-security-policy" in client.get("/").headers


def test_nothing_is_loaded_from_outside(tmp_path):
    client, _, text = open_screen(saved(tmp_path, row()))
    theme = client.get("/check/theme.css").text
    assert "fonts.googleapis" not in theme and "@import" not in theme and "url('http" not in theme
    graph = unescape(re.search(r'srcdoc="([^"]*)"', text)[1])
    tags = re.findall(r"<(?:script|link)\b[^>]*>", re.sub(r"<!--.*?-->", "", graph, flags=re.S))
    assert not [t for t in tags if "src=" in t or "href=" in t]


def test_warns_when_results_are_older_than_the_graph(tmp_path):
    _, _, text = open_screen(saved(tmp_path, row()))
    assert "그래프나 코드가 바뀌었습니다" in text
    now = {"fingerprint": fingerprint("fake", DATA.parent), "model": "fake", "started": "x", "rows": [row()]}
    _, _, text = open_screen(save(tmp_path, json.dumps(now, ensure_ascii=False)))
    assert "그래프나 코드가 바뀌었습니다" not in text


def test_without_results(tmp_path):
    client, _, text = open_screen(tmp_path / "results.json")
    assert "아직 평가 결과가 없습니다" in text
    assert client.get("/").status_code == 200


@pytest.mark.parametrize("broken", ["", "{", "[]", '{"rows": 1}', '{"model": "m", "started": "s", "rows": []}',
                                    '{"model": "m", "started": "s", "rows": [{"id": "C-01", "graph": "v1"}]}'])
def test_broken_results_do_not_stop_the_server(tmp_path, broken):
    client, _, text = open_screen(save(tmp_path, broken))
    assert "평가 결과를 읽지 못했어요" in text and str(tmp_path) not in text
    assert client.get("/").status_code == 200 and client.get("/healthz").json() == {"ok": True}


def test_answers_cannot_run_scripts(tmp_path):
    fact = {"h": "cue-route", "r": ATTACK, "t": ATTACK, "t_type": "Tech", "source": SOURCE | {"path": ATTACK}}
    found = {"names": [], "facts": [fact], "rejected": [fact], "unknown": [], "paths": []}
    _, _, text = open_screen(saved(tmp_path, row(answer=ATTACK, found=found, failure_stage=ATTACK)))
    assert "<script" not in text and "<img" not in text
    assert "&lt;script&gt;window.hacked=1" in text
    assert "그릴 수 없는 이름" in text


def test_one_side_and_no_facts(tmp_path):
    empty = {"names": [], "facts": [], "rejected": [], "unknown": [], "paths": []}
    results = Results(DATA, saved(tmp_path, row(found=empty, failure_stage="retrieve")))
    html = question_html(results, "C-01")
    assert "조회한 사실이 없습니다" in html and "결과가 아직 없습니다" in html and STOPPED["retrieve"] in html
    assert "<iframe" not in html and "retrieve" not in html
    assert "문항을 골라" in question_html(results, "없는 문항")


def test_graph_hides_internal_names(tmp_path):
    results = Results(DATA, saved(tmp_path, row()))
    html = question_html(results, "C-01")
    assert 'sandbox="allow-scripts"' in html and "allow-same-origin" not in html
    assert "USES_TECH" not in unescape(re.sub(r'srcdoc="[^"]*"', "", html))
    assert '"title": "USES_TECH"' not in unescape(html)


def test_attributes_are_not_drawn_as_nodes():
    graph = fact_graph([{"h": "cue-route", "r": "uses_3d", "t": False, "t_type": "속성"},
                        {"h": "cue-route · 기능", "r": "LOCATED_IN", "t": "cue-route/a.py", "t_type": "File"}])
    assert sorted(kind for kind, _ in graph) == ["File", "Implementation", "Repo"]


def test_relation_names_match_the_ask_screen():
    block = re.search(r"const RELATION = \{(.*?)\}", (STATIC / "ask.js").read_text("utf-8"), re.S)[1]
    names = dict(re.findall(r"(\w+): '([^']*)'", block))
    assert names and names.items() <= RELATION.items()


def test_turned_off_screen_does_not_import_gradio():
    code = ("import sys\n"
            "from fastapi.testclient import TestClient\n"
            "from repo_graph.web.server import create_app\n"
            "client = TestClient(create_app())\n"
            "assert client.get('/check').status_code == 404\n"
            "assert client.get('/api/graph').json()['check'] is False\n"
            "assert client.get('/').status_code == 200\n"
            "assert 'gradio' not in sys.modules\n")
    env = os.environ | {"CHECK_SCREEN": "0", "PYTHONPATH": str(ROOT / "src")}
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr


def test_lines_in_the_small_graph_keep_their_evidence():
    fact = {"h": "cue-route", "r": "USES_TECH", "t": "React", "t_type": "Tech", "source": {"repo": "cue-route", "path": "web/package.json", "sha": "a" * 40}}
    edges = graph_data(fact_graph([fact, {**fact, "t": "Vue", "source": None}]))["edges"]
    assert [[s["path"] for s in e["sources"]] for e in edges] == [["web/package.json"], []]


def test_questions_only_for_v1_show_one_side(tmp_path):
    _, components, text = open_screen(saved(tmp_path, row("v0"), row(), row(id="C-13")))
    labels = [label for label, _ in next(c for c in components if c["type"] == "dropdown")["props"]["choices"]]
    assert labels[0].startswith("C-01 · LangGraph") and labels[1].startswith("C-13 · [v1만] Qwen") and "v1만" in text
    results = Results(DATA, tmp_path / "results.json")
    alone, both = question_html(results, "C-13"), question_html(results, "C-01")
    assert "v0 ·" not in alone and "v1 ·" in alone and "ck-one" in alone and "v1만 돌렸습니다" in alone
    assert "v0 ·" in both and "ck-one" not in both
