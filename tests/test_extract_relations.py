"""extract_relations.py가 기대 개수를 내고, 틀린 입력을 알리는지 확인한다.

근거: docs/03-graph-schema.md 기대 개수

이력
2026-12-28  eple  처음 작성 — 관계 추출 테스트
2026-12-28  eple  새 노드, 별칭, 부정 질문 테스트 추가
2026-12-28  eple  서비스 종류 테스트 추가
2026-12-28  eple  구현 사례 상세 층 테스트 추가
2026-12-28  eple  언어와 보조 도구 테스트 추가
2026-12-28  eple  문서 종류와 생성일 테스트 추가
2026-12-29  eple  설정 파일로 알아보는 기술, AI 모델 테스트 추가
"""

import copy
import json
from pathlib import Path

import pytest

import extract_relations as e

DATA = Path(__file__).parent / "fixtures" / "four-repos"


@pytest.fixture
def inputs():
    read = lambda p: json.loads(p.read_text("utf-8"))
    snaps = [read(p) for p in sorted((DATA / "snapshot").glob("*.json"))]
    return copy.deepcopy([snaps, read(DATA / "tech_names.json"), read(DATA / "profiles.json"), read(DATA / "aliases.json"),
                          read(DATA / "implementations.json")])


def tails(graph, repo, rel):
    return {t["t"] for t in graph["triples"] if t["h"] == repo and t["r"] == rel}


def test_expected_counts(inputs):
    graph, _, notes = e.extract(*inputs)
    assert e.count(graph["v0"]) == {"Language": 7, "Library": 22, "Repo": 4, "노드": 33, "USES_LANGUAGE": 14, "DEPENDS_ON": 29, "관계": 43}
    assert e.count(graph["v1"]) == {
        "Architecture": 6, "Database": 1, "Deployment": 3, "Domain": 4, "Helper": 2, "Language": 7, "Metric": 2, "Repo": 4,
        "Service": 5, "Tech": 17, "노드": 51,
        "USES_TECH": 22, "HAS_ARCHITECTURE": 8, "IN_DOMAIN": 4, "INTEGRATES_WITH": 5, "MEASURED_BY": 2, "DEPLOYED_ON": 4,
        "USES_DATABASE": 1, "USES_LANGUAGE": 14, "USES_HELPER": 3, "관계": 63}
    assert [n for n in notes if not n.startswith("아직 확인받지")] == []


def test_check_question_answers(inputs):
    v1 = e.extract(*inputs)[0]["v1"]
    news, cue, forest = (tails(v1, r, "USES_TECH") for r in ("discord-newsletter", "cue-route", "healing-forest-trip"))
    assert news & cue == {"LangGraph", "OpenAI SDK", "Google GenAI SDK", "Pydantic"}
    assert cue & forest == {"React"} and not news & forest
    assert tails(v1, "json-viewer", "USES_TECH") == set()
    assert {r["name"]: r["main_language"] for r in v1["repos"]} == {
        "cue-route": "Python", "discord-newsletter": "Python", "healing-forest-trip": "TypeScript", "json-viewer": "JavaScript"}


def test_every_triple_has_a_source(inputs):
    graph = e.extract(*inputs)[0]
    for t in graph["v0"]["triples"] + graph["v1"]["triples"] + graph["v1"]["detail"]["triples"]:
        assert t["source"]["path"] and len(t["source"]["sha"]) == 40 and t["h"].startswith(t["source"]["repo"])
        assert t["method"] in {"code", "confirmed", "proposed"}


def test_same_input_same_output(inputs):
    first = e.extract(*inputs)
    inputs[0].reverse()
    assert e.extract(*inputs) == first


def test_unknown_package_is_kept_and_reported(inputs):
    inputs[0][0]["dependencies"].append({"name": "brand-new", "path": "x"})
    graph, _, notes = e.extract(*inputs)
    assert "brand-new" in tails(graph["v1"], inputs[0][0]["repo"], "USES_TECH")
    assert any("brand-new" in n for n in notes)


def test_unconfirmed_repo_gets_no_architecture(inputs):
    del inputs[2]["repos"]["cue-route"]
    graph, cands, notes = e.extract(*inputs)
    assert tails(graph["v1"], "cue-route", "HAS_ARCHITECTURE") == set()
    assert next(r for r in graph["v1"]["repos"] if r["name"] == "cue-route")["uses_agent"] is None
    assert "풀스택 웹" in cands["cue-route"]["architecture"] and notes


def test_difference_from_confirmed_value_is_reported(inputs):
    inputs[2]["repos"]["healing-forest-trip"]["uses_3d"] = False
    assert any("uses_3d" in n for n in e.extract(*inputs)[2])


def test_architecture_outside_the_list_is_an_error(inputs):
    inputs[2]["repos"]["cue-route"]["architecture"]["새 이름"] = "x"
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_duplicate_alias_is_an_error(inputs):
    inputs[1]["tech"]["Other"] = ["react"]
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_negative_questions(inputs):
    v1 = e.extract(*inputs)[0]["v1"]
    react_not_3d = [r["name"] for r in v1["repos"] if "React" in tails(v1, r["name"], "USES_TECH") and r["uses_3d"] is False]
    agent_no_metric = [r["name"] for r in v1["repos"] if r["uses_agent"] and "Metric" in r["absent"]]
    assert react_not_3d == ["cue-route"]
    assert agent_no_metric == ["discord-newsletter"]


def test_missing_value_is_unknown_not_absent(inputs):
    del inputs[2]["repos"]["discord-newsletter"]["metric"]
    graph, _, notes = e.extract(*inputs)
    assert "Metric" not in next(r for r in graph["v1"]["repos"] if r["name"] == "discord-newsletter")["absent"]
    assert any("metric" in n and "모름" in n for n in notes)


def test_proposed_until_confirmed(inputs):
    inputs[2]["confirmed_fields"] = ["architecture"]
    methods = {t["r"]: t["method"] for t in e.extract(*inputs)[0]["v1"]["triples"]}
    assert methods["IN_DOMAIN"] == "proposed" and methods["HAS_ARCHITECTURE"] == "confirmed" and methods["USES_TECH"] == "code"


def test_aliases_find_one_node(inputs):
    index = e.alias_index(e.extract(*inputs)[0]["v1"]["nodes"])
    for word, name in {"랭그래프": "LangGraph", "react-dom": "React", "숲속여행": "healing-forest-trip", "postgres": "PostgreSQL", "langgraph": "LangGraph"}.items():
        assert index[word][1] == name


def test_ambiguous_alias_is_an_error(inputs):
    inputs[3]["Tech"]["React"] = ["랭그래프"]
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_service_kinds(inputs):
    nodes = e.extract(*inputs)[0]["v1"]["nodes"]
    kinds = {n["name"]: n["kind"] for n in nodes if n["type"] == "Service"}
    assert kinds["Neon"] == "클라우드 DB" and kinds["Google 로그인"] == "로그인"


def test_supabase_is_a_service_not_a_tech(inputs):
    snap = next(s for s in inputs[0] if s["repo"] == "json-viewer")
    snap["dependencies"] = [{"name": "@supabase/supabase-js", "path": "package.json"}]
    graph, cands, notes = e.extract(*inputs)
    assert tails(graph["v1"], "json-viewer", "USES_TECH") == set()
    assert "Supabase" in cands["json-viewer"]["service"]
    assert any("Supabase" in n for n in notes)


def test_service_without_a_kind_is_an_error(inputs):
    del inputs[2]["service_kinds"]["Neon"]
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_detail_layer_counts(inputs):
    detail = e.extract(*inputs)[0]["v1"]["detail"]
    assert e.count(detail) == {
        "Document": 16, "Feature": 16, "File": 31, "Implementation": 18, "노드": 81,
        "HAS_IMPLEMENTATION": 18, "IMPLEMENTS": 18, "LOCATED_IN": 32, "EXPLAINED_BY": 19, "관계": 87}


def test_feature_leads_to_files_and_reasons(inputs):
    links = e.extract(*inputs)[0]["v1"]["detail"]["triples"]
    impls = {t["h"] for t in links if t["r"] == "IMPLEMENTS" and t["t"] == "프롬프트 인젝션 방어"}
    reach = lambda rel: {t["t"] for t in links if t["h"] in impls and t["r"] == rel}
    assert impls == {"discord-newsletter · 프롬프트 인젝션 방어", "cue-route · 프롬프트 인젝션 방어"}
    assert len(reach("LOCATED_IN")) == 5
    assert reach("EXPLAINED_BY") == {"cue-route/docs/05-security.md", "discord-newsletter/docs/decisions/0006-prompt-injection-defense.md"}


@pytest.mark.parametrize("change", [
    {"files": ["no/such/file.py"]}, {"docs": ["docs/none.md"]}, {"files": []}, {"summary": ""},
    {"feature": "목록에 없음"}, {"repo": "other-repo"}])
def test_bad_implementation_is_an_error(inputs, change):
    inputs[4]["implementations"][0] |= change
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_duplicate_implementation_is_an_error(inputs):
    inputs[4]["implementations"].append(inputs[4]["implementations"][0])
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_evidence_file_must_exist(inputs):
    inputs[2]["repos"]["cue-route"]["domain"] = {"교육·학습": "docs/none.md"}
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_original_package_names_are_kept(inputs):
    v1 = e.extract(*inputs)[0]["v1"]
    react = next(t for t in v1["triples"] if t["h"] == "healing-forest-trip" and t["t"] == "React")
    assert react["packages"] == ["react", "react-dom"]
    assert tails(v1, "healing-forest-trip", "USES_HELPER") == {"cross-env"}


def test_missing_files_fail_without_a_path(tmp_path, capsys):
    assert e.main(["--data", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "repos.json" in err and str(tmp_path) not in err


KINDS = json.loads((Path(__file__).parents[1] / "data" / "doc_kinds.json").read_text("utf-8"))


@pytest.mark.parametrize("path,kind", [
    ("docs/poc/03-player-sync.md", "PoC"), ("poc/poc03_player_sync.html", "PoC"), ("docs/poc/README.md", "PoC"),
    ("docs/mockups/lab-wireframe.html", "목업·시안"), ("docs/ui-mockup-2.html", "목업·시안"),
    ("docs/decisions/0006-prompt-injection-defense.md", "결정 기록"), ("docs/decisions/0003-llm-providers.md", "결정 기록"),
    ("docs/01-prd.md", "기획·PRD"), ("docs/SECURITY.md", "보안 문서"), ("docs/17-security-test-plan.md", "보안 문서"),
    ("docs/08-open-questions.md", "열린 질문"), ("docs/11-api-contract.md", "데이터·API"), ("AGENTS.md", "AI 작업 지침"),
    ("docs/records/ai-usage-x.md", "AI 활용 기록"), ("docs/08-token-usage.md", "AI 활용 기록"), ("docs/usage.md", "실행·배포"),
    (".env.example", "환경 설정 예시"), ("web/.env.local.example", "환경 설정 예시"), (".env", None),
    ("docs/records/review-x.md", "테스트 문서"), ("docs/review.md", None),
    ("README.md", None), ("src/security.py", None), ("docs/_template.md", None), ("docs/poc/_template.md", None),
    ("poc/results/poc01.json", None), ("tests/fixtures/prd.md", None), ("docs/03-routing.md", None)])
def test_document_kinds(path, kind):
    assert e.documents([path], KINDS)[0] == ({kind: [path]} if kind else {})


def test_document_edges_keep_every_file(inputs):
    snap = next(s for s in inputs[0] if s["repo"] == "json-viewer")
    snap["paths"] += ["docs/decisions/0001-a.md", "docs/decisions/README.md"]
    graph = e.extract(*inputs, KINDS)[0]["v1"]
    edge = next(t for t in graph["triples"] if t["h"] == "json-viewer" and t["t"] == "결정 기록")
    assert edge["files"] == ["docs/decisions/README.md", "docs/decisions/0001-a.md"]
    assert edge["source"]["path"] == "docs/decisions/README.md" and edge["method"] == "code"


def test_created_day_is_korean_time():
    assert e.created_day({"created_at": "2026-12-07T15:22:12Z"}) == "2026-12-08"
    assert e.created_day({}) is None


def test_documents_without_a_kind_are_listed():
    assert e.documents(["docs/03-routing.md", "README.md", "src/a.py"], KINDS) == ({}, ["docs/03-routing.md"])


def test_tools_known_by_a_config_file(inputs):
    inputs[1]["files"] = {"Hugo": ["hugo.toml"]}
    root, nested = (next(s for s in inputs[0] if s["repo"] == r) for r in ("json-viewer", "cue-route"))
    root["paths"].append("hugo.toml")
    nested["paths"].append("samples/hugo.toml")
    graph = e.extract(*inputs)[0]
    edge = next(t for t in graph["v1"]["triples"] if t["t"] == "Hugo")
    assert (edge["h"], edge["source"]["path"], edge["method"]) == ("json-viewer", "hugo.toml", "code")
    assert tails(graph["v1"], "cue-route", "USES_TECH") & {"Hugo"} == set() and "Hugo" not in str(graph["v0"]["triples"])


def test_models_keep_exact_names(inputs):
    inputs[2]["model_makers"] = {"GPT": "OpenAI"}
    inputs[2]["repos"]["cue-route"]["model"] = {"GPT": {"path": "README.md", "names": ["gpt-6-luna"]}}
    inputs[2]["repos"]["json-viewer"]["model"] = {}
    graph, _, notes = e.extract(*inputs)
    edge = next(t for t in graph["v1"]["triples"] if t["r"] == "USES_MODEL")
    assert (edge["t"], edge["packages"], edge["method"]) == ("GPT", ["gpt-6-luna"], "proposed")
    absent = {r["name"]: "Model" in r["absent"] for r in graph["v1"]["repos"]}
    assert absent["json-viewer"] and not absent["discord-newsletter"]
    assert any("discord-newsletter: model" in n for n in notes) and any("model" in n for n in notes if n.startswith("아직"))


def test_model_evidence_must_exist(inputs):
    inputs[2]["model_makers"] = {"GPT": "OpenAI"}
    inputs[2]["repos"]["cue-route"]["model"] = {"GPT": {"path": "no/file", "names": ["x"]}}
    with pytest.raises(e.ExtractError):
        e.extract(*inputs)


def test_model_without_a_written_name_is_kept_and_reported(inputs):
    inputs[2]["model_makers"] = {"Claude": "Anthropic"}
    inputs[2]["repos"]["cue-route"]["model"] = {"Claude": {"path": "README.md", "names": [], "confirmed": True}}
    graph, _, notes = e.extract(*inputs)
    edge = next(t for t in graph["v1"]["triples"] if t["r"] == "USES_MODEL")
    assert (edge["packages"], edge["method"]) == ([], "confirmed") and any("모델명이" in n for n in notes)
