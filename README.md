# repo-graphrag

GitHub 공개 저장소의 기술과 아키텍처를 지식 그래프로 만들고, 그래프를 조회해 근거와 함께 답하는 에이전트입니다. [eple-lab](https://github.com/eple-lab)의 작업을 처음 보는 사람이 어떤 기술과 구조로 무엇을 만들었는지, 프로젝트가 서로 어떻게 이어지는지 찾도록 돕습니다. 지금은 공개 저장소 4개([discord-newsletter](https://github.com/eple-lab/discord-newsletter), [cue-route](https://github.com/eple-lab/cue-route), [healing-forest-trip](https://github.com/eple-lab/healing-forest-trip), [json-viewer](https://github.com/eple-lab/json-viewer))를 담았습니다.

## 할 수 있는 질문

아래 답은 확인 문항의 기대 답으로, 그래프를 따라가면 찾을 수 있는 내용입니다.

| 질문 | 그래프로 찾을 수 있는 답 |
| --- | --- |
| discord-newsletter와 healing-forest-trip을 기술로 잇는 프로젝트는? | cue-route |
| 에이전트 워크플로이면서 풀스택 웹인 프로젝트는? | cue-route |
| 평가지표를 쓰지 않는 에이전트 프로젝트는? | discord-newsletter |
| 프롬프트 인젝션 방어는 어느 프로젝트의 어떤 파일에 있고, 이유는 어디에 적혀 있나? | discord-newsletter의 `security/` 파일들(이유는 결정 0006), cue-route의 `injection.py`와 `llm/base.py`(이유는 `docs/05-security.md`) |

## 스키마를 바꾼 이유

처음 스키마(v0)는 언어와 의존성 패키지만 담아 "어떤 패키지가 설치돼 있나"만 알 수 있습니다. "무엇을 어떤 구조로 만들었나"에 답하려고, 바꾼 스키마(v1)에는 아키텍처, 도메인, 외부 서비스, 평가지표, 배포, DB와 Agent·3D 속성을 더했습니다. 언어는 거의 모든 프로젝트를 이어 뜻있는 연결을 가리므로, 켜고 끌 수 있게 넣었습니다.

| 바꾸기 전 (v0) | 바꾼 후 (v1) |
| --- | --- |
| ![v0 그래프. json-viewer가 CSS, HTML, JavaScript로 cue-route와 이어져 있습니다](output/graph_v0.png) | ![v1 그래프. 프로젝트가 아키텍처, 배포, 기술로 이어져 있습니다](output/graph_v1.png) |

두 그림은 `cue-route`에서 두 걸음 안쪽만 같은 조건으로 그린 것이고, v1은 언어를 끈 모습입니다. 대가도 있습니다. 결정 기록을 노드로 넣지 않아, 설계가 바뀌어 온 과정은 따라갈 수 없습니다. 자세한 내용은 [그래프 스키마](docs/03-graph-schema.md)에 있습니다.

v1에는 저장소 안으로 들어가는 **구현 사례 층**도 있어, 기능에서 파일과 이유를 적은 문서까지 이어집니다. v1 그래프에서 프로젝트를 누르면 아래와 같은 상세 그래프로 갑니다.

![cue-route의 상세 그래프. 구현 사례 다섯 개가 기능, 파일, 이유 문서로 이어져 있습니다](output/graph_detail_cue-route.png)

움직여 볼 수 있는 HTML은 저장소를 받은 뒤 `output/graph_v1.html`을 브라우저로 열면 됩니다.

## 구조

```mermaid
flowchart TB
    Q["질문"] --> I["parse (LLM)<br/>관계, 대상, 조건 고르기"]
    I --> R["retrieve (코드)<br/>노드 찾고 그래프 조회"]
    R -->|"이름을 못 찾거나 결과 없음"| N["근거 없음<br/>LLM을 더 부르지 않음"]
    R -->|"결과 있음"| W["answer (LLM)<br/>조회 결과만 보고 답 쓰기"]
    W --> K["check (코드)<br/>답의 이름을 조회 결과와 대조"]
    K --> O["답과 근거"]
    N --> O
```

LLM은 고르기와 쓰기만 하고, 찾기와 검사는 코드가 합니다. 질문 하나에 LLM은 최대 2번 부릅니다. 답에 근거 없는 이름이 나오면 모델의 답을 버리고 조회 결과를 그대로 보여 줍니다. 그래프를 만들 때는 LLM을 쓰지 않습니다.

Python 3.12, LangGraph, `networkx`, FastAPI, `pyvis`를 씁니다. LLM은 Gemini(기본)와 OpenAI 가운데 고릅니다. OpenAI 연결은 아직 가짜 응답으로만 시험했습니다.

## 평가

확인 문항 12건과 없는 저장소를 묻는 1건을 실제 Gemini(`gemini-3.5-flash-lite`)로 바꾸기 전(v0)과 후(v1) 그래프에 돌렸습니다. 언어를 v1에 다시 넣기 전의 결과이며, 저장소를 늘린 뒤 다시 잽니다. 1차에서 v0에 불리한 실수를 찾아 고친 뒤 다시 잰 2차 결과입니다.

| 지표 | v0 | v1 |
| --- | ---: | ---: |
| 답변 F1 | 0.333 | 0.955 |
| Context Recall | 0.364 | 0.876 |
| 충실도 | 1.000 | 1.000 |
| 근거가 없을 때 거절 | 1/2 | 2/2 |

- 차이는 거의 모두 v0에 없던 정보를 묻는 문항에서 나왔습니다. 물을 수 있는 것이 늘어난 효과입니다.
- JavaScript가 들어 있는 프로젝트를 모두 찾는 문항은 바꾼 뒤 오히려 나빠졌습니다. 언어 노드를 뺀 대가입니다.
- 한 번씩만 돌렸고, 사람 판정은 아직입니다.
- 문항과 스키마를 같은 때 만들었으므로, 처음 보는 질문의 점수는 이보다 낮을 수 있습니다.

지표의 뜻과 틀린 문항의 원인은 [평가 기록](docs/08-evaluation.md#평가-기록)에 있습니다.

## 실행 방법

[uv](https://docs.astral.sh/uv/)가 필요합니다. 저장소를 받은 뒤, 아래 명령은 모두 저장소 맨 위에서 실행합니다.

```powershell
git clone https://github.com/eple-lab/repo-graphrag.git
```

```powershell
cd repo-graphrag
```

### 키 없이 되는 것

둘러보기 화면과 검색을 켭니다. 터미널에 주소가 나오면 http://127.0.0.1:8000 을 엽니다. 처음 켤 때는 시간이 걸릴 수 있습니다.

```powershell
uv run python app.py
```

전후 개수 표를 다시 만듭니다.

```powershell
uv run python build_graph.py
```

전후 그래프를 HTML로 다시 그립니다.

```powershell
uv run python visualize.py
```

테스트를 돌립니다.

```powershell
uv run pytest -q
```

### 키가 필요한 것

질문하기 화면은 위의 `app.py`로 켠 뒤 화면에 키를 직접 넣으면 됩니다. 터미널에서 물을 때는 `.env` 파일을 만들고 `LLM_PROVIDER`와 그 제공자의 키를 채웁니다. 설명은 [.env.example](.env.example)에 있습니다.

```powershell
Copy-Item .env.example .env
```

터미널에서 질문합니다. `--yes`를 붙여야 모델을 실제로 부르며, 요금이 들 수 있습니다. `--yes`를 빼면 모델 이름과 최대 호출 수만 알려 줍니다(이때도 키는 채워져 있어야 합니다).

```powershell
uv run --env-file .env python agent.py "React를 쓰지만 3D는 쓰지 않는 프로젝트는?" --yes
```

확인 문항을 전후 그래프에 돌려 평가합니다. 여러 번 호출하므로 먼저 `--yes` 없이 호출 상한을 확인하는 것을 권합니다.

```powershell
uv run --env-file .env python evaluate.py --yes
```

## 화면과 도구

| 이름 | 하는 일 | 키 |
| --- | --- | --- |
| 둘러보기 (`/`) | 프로젝트를 눌러 구현 사례와 파일까지 펼치고, 이름과 별칭으로 찾고, Agent·3D·주요 언어로 거릅니다 | 필요 없음 |
| 질문하기 (`/` 안의 탭) | 새 질문에 답하고 조회한 사실, 원문 링크, 이어진 길을 보여 줍니다. 키는 저장하지 않습니다 | 방문자의 키 |
| 결과 확인 (`/check`) | 문항마다 v0·v1의 답, 조회한 사실, 부분 그래프를 나란히 봅니다. `CHECK_SCREEN=0`이면 꺼집니다 | 필요 없음 |
| [tools/](tools/README.md) | 공개 저장소를 모으고 관계를 뽑습니다. LLM 없이 표준 라이브러리만 씁니다 | 필요 없음 |

## 폴더

| 위치 | 내용 |
| --- | --- |
| `src/repo_graph/` | 스키마, 그래프 조회, 에이전트, 평가, LLM 연결, 화면 |
| `tools/` | 수집·추출 도구 |
| `data/` | 저장소 스냅샷, 사람이 확인한 값, 삼중항, 확인 문항 |
| `output/` | 전후 그래프, 개수 표, 평가 결과 |
| `tests/` | 테스트 |
| `docs/` | 설계 문서와 결정 기록 |

만든 과정과 결과는 [보고서](REPORT.md)에 한 편으로 정리했습니다. 문서는 [문서 목차](docs/README.md)에서 시작합니다. 주요 문서는 [개요](docs/00-overview.md), [아키텍처](docs/02-architecture.md), [확인 문항](docs/05-check-questions.md), [평가 지표](docs/08-evaluation.md), [결정 기록](docs/decisions/README.md)입니다.

## 지금 상태

된 것
- 수집·추출 도구, v0·v1 그래프와 전후 시각화
- 둘러보기, 검색, 질문하기, 결과 확인 화면
- 터미널 에이전트와 평가 명령, 전후 평가

아직 안 된 것
- 평가 답의 사람 판정
- 준비된 질문의 저장된 답
- 인터넷 배포. 배포 주소는 아직 없습니다
- 저장소 확장
