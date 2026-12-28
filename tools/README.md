# 저장소 관계 추출 도구

공개 GitHub 저장소에서 언어, 라이브러리, 아키텍처·배포·DB 후보를 뽑고 사람이 정한 값과 합쳐 그래프용 JSON으로 만듭니다. **LLM을 부르지 않고**, Python 3.12 표준 라이브러리만 씁니다. 다른 프로젝트에서는 `.py` 파일 두 개와 `data/`의 설정 여섯 개를 복사해 쓰면 됩니다.

| 도구 | 하는 일 | 네트워크 |
| --- | --- | --- |
| `collect_repos.py` | 저장소 → `data/snapshot/<저장소>.json` | GitHub 읽기만 |
| `extract_relations.py` | 스냅샷 → `data/triples.json`, `data/candidates.json` | 안 씀 |

`scan_hidden_text.py`는 저장소의 README와 근거 문서에 사람 눈에 안 보이는 지시문이 숨어 있는지 찾아 `data/security_scan.json`에 남깁니다. 저장소를 더하거나 커밋을 바꾸면 다시 돌립니다.

## 실행
저장소 맨 위에서 실행합니다.
```powershell
uv run python tools/collect_repos.py
```
```powershell
uv run python tools/extract_relations.py
```

정상이면 이렇게 나옵니다.
```text
v0 Language 10  Library 44  Repo 23  노드 77  USES_LANGUAGE 66  DEPENDS_ON 80  관계 146
v1 Architecture 8  …  Repo 23  Service 13  Tech 41  노드 145  …  관계 426
v1 상세 Document 70  Feature 45  File 120  Implementation 79  노드 314  …  관계 395
```
`확인 필요:`로 시작하는 줄이 나오면 이름표에 없는 패키지, 깨진 의존성 파일, 확인하지 않은 값이 있다는 뜻입니다.

## 설정 파일
| 파일 | 내용 | 누가 고치나 |
| --- | --- | --- |
| `data/repos.json` | 계정, 저장소 허용 목록, 고정할 커밋(`sha`), 저장하지 않을 경로(`hide`, 정규식) | 사람 |
| `data/tech_names.json` | 합칠 패키지 이름(`tech`), 설정 파일로 알아볼 기술(`files`), 서비스로 볼 패키지(`service`), 뺄 패키지(`skip`) | 사람 |
| `data/profiles.json` | 아키텍처, 도메인, 서비스, 평가지표, 배포, DB, Agent·3D 여부와 근거 파일. `confirmed_fields`에는 확인받은 항목만, `service_kinds`에는 서비스의 종류를 적음 | 사람 |
| `data/doc_kinds.json` | 파일 이름으로 문서 종류를 가르는 규칙. 위에서부터 처음 맞는 종류에 넣음 | 사람 |
| `data/aliases.json` | 노드의 별칭. 기술의 패키지 이름은 저절로 들어감 | 사람 |
| `data/implementations.json` | 구현 사례: 기능, 한 줄 설명, 한계, 파일, 이유를 적은 문서, 먼저 볼 곳 | 사람 |
| `data/candidates.json` | 코드가 짐작한 값과 근거. 그래프에는 들어가지 않음 | 도구 |

## 값이 없을 때
- `"database": {}`처럼 **비워 두면** "없음을 확인함"입니다. 결과의 `absent`에 들어갑니다.
- 항목을 **아예 적지 않으면** "모름"입니다. `확인 필요:`로 알리고, 부정 질문의 답에 쓰면 안 됩니다.

## 저장소 더하기
1. `data/repos.json`에 이름을 넣습니다. `sha`를 빼면 최신 커밋을 쓰고, 결과 파일에 적힌 값을 옮겨 고정합니다.
2. 두 도구를 차례로 실행합니다.
3. `data/candidates.json`의 후보와 근거를 보고 `data/profiles.json`에 확인한 값을 적습니다.
4. 추출 도구를 다시 실행하고, `확인 필요:` 줄이 없는지 봅니다.

## 지키는 것
- 근거로 적은 파일이 고정한 커밋에 없으면 오류를 냅니다.
- 비공개 저장소와 fork는 내용을 읽기 전에 거부합니다.
- 저장소 하나라도 실패하면 수집 결과를 저장하지 않습니다.
- 문서 원문, 작성자, 이메일은 저장하지 않습니다.
- 로그인 없이는 1시간에 60번까지만 조회할 수 있습니다. 저장소마다 3번쯤 조회하므로 20개가 넘으면 `GITHUB_TOKEN`이 필요합니다.
- `GITHUB_TOKEN` 환경변수는 선택이며 `api.github.com`에만 보냅니다. `.env` 파일을 저절로 읽지는 않습니다.

## 못 하는 것
- 실행 의존성만 읽습니다. `node_modules`에 깔린 하위 패키지, 개발 의존성, 코드의 `import`는 보지 않습니다.
- `pyproject.toml`, `requirements*.txt`, `package.json`만 두 단계 폴더까지 읽습니다.
- 언어 비율은 GitHub이 최신 커밋 기준으로만 알려 줍니다. `sha`를 고정해도 다시 수집하면 달라질 수 있어 스냅샷을 함께 보관합니다.
- 구현 사례를 저절로 찾지 못합니다. 파일과 문서를 읽고 적어야 하며, 파일이 있는지만 확인하고 설명이 맞는지는 확인하지 못합니다.
- 도메인과 평가지표는 후보를 내지 못하고, 서비스는 `service`에 적은 패키지가 있을 때만 냅니다. 원문을 읽고 적어야 합니다.
- 아키텍처, 배포, DB 후보는 의존성과 폴더, 설정 파일로 짐작한 것입니다. 시작 저장소 4개에서는 모두 같았지만, 늘린 19개 가운데 7개에서는 아키텍처가 사람이 정한 값과 달랐습니다. 꼭 사람이 확인해야 합니다.

## 테스트
```powershell
uv run pytest -q
```
