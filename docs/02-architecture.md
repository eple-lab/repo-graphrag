# 아키텍처

상태: 폴더 구조와 배포는 확정 ([D-0004](decisions/0004-project-structure.md), [D-0006](decisions/0006-deploy-demo.md)), 나머지는 확인 대기

## 4층
| 층 | 내용 |
| --- | --- |
| 비즈니스 | 저장소를 처음 보는 사람이 어떤 기술과 구조로 만들었는지, 프로젝트가 어떻게 이어지는지 찾는다 |
| 애플리케이션 | 수집 → 추출 → 그래프 → 에이전트 → 화면 |
| 데이터 | 저장소 스냅샷, 확인한 저장소별 값, 삼중항 JSON(v0, v1), 확인 문항 JSON |
| 기술 | Python 3.12, uv, `networkx`, LangGraph, `vis-network`, 배포는 Render([D-0006](decisions/0006-deploy-demo.md)). LLM은 [D-0008](decisions/0008-llm-providers.md) |

## 데이터 흐름
```mermaid
flowchart TB
    G["GitHub 공개 저장소"] --> C["tools/collect_repos.py<br/>허용 목록, 공개 여부, SHA"]
    C --> S["data/snapshot"]
    S --> E["tools/extract_relations.py<br/>LLM 없음"]
    E --> T["data/triples.json<br/>출처 포함"]
    E --> H["아키텍처·배포·DB·Agent·3D 후보"]
    H -->|"eple 확인"| F["data/profiles.json"]
    F --> V1
    T --> V0["그래프 v0"]
    T --> V1["그래프 v1"]
    V0 --> P["같은 조건의 시각화와 개수 비교"]
    V1 --> P
    V0 --> A["LangGraph 에이전트"]
    V1 --> A
    A --> U["데모 화면"]
```

같은 에이전트에 그래프만 바꿔 넣습니다. 그래야 결과 차이가 스키마에서 왔다고 말할 수 있습니다.

## 에이전트 흐름
```mermaid
flowchart TB
    Q["질문"] --> I["parse<br/>LLM이 관계, 대상, 속성 조건 고르기"]
    I --> R["retrieve<br/>코드가 이름과 별칭으로 노드를 찾고 그래프 조회"]
    R -->|"이름을 못 찾거나 결과 없음"| N["no_evidence<br/>LLM 없이 근거 없음"]
    R -->|"결과 있음"| W["answer<br/>LLM이 조회 결과만 보고 답하기"]
    W --> K["check<br/>답의 이름을 조회 결과와 대조"]
    K --> O["화면"]
    N --> O
```

| State 필드 | 내용 |
| --- | --- |
| `question` | 사용자 질문 |
| `graph_version` | `v0` 또는 `v1` |
| `plan` | 고른 관계, 대상 이름, 속성 조건(Agent, 3D, 주요 언어), **제외 조건** |
| `found` | 조회한 사실(출처 포함), 경로, 조건에 맞지 않아 뺀 것, 확인하지 못한 저장소(`unknown`) |
| `answer`, `names` | 답과 답에 든 이름 |
| `calls`, `tokens` | 모델 호출 수와 토큰 |
| `failure_stage` | `link`, `retrieve`, `declined`, `answer` 가운데 멈춘 곳 |

`failure_stage`가 있으면 틀린 문항의 원인을 바로 나눌 수 있습니다. LLM은 질문 하나에 최대 2번 부릅니다. `check`에서 근거에 없는 이름이 나오면 모델의 답을 버리고 조회 결과를 그대로 보여 줍니다.

## 화면
둘러보기(`/`)는 직접 만든 HTML, 결과 확인(`/check`)은 Gradio입니다 ([D-0011](decisions/0011-two-screens.md)).

| 화면 | 하는 일 | LLM |
| --- | --- | --- |
| 둘러보기 | 프로젝트를 누르면 구현 사례와 파일까지 펼치기, Agent·3D·주요 언어로 거르기(포함과 제외) | 안 씀 |
| 결과 확인 | 문항마다 v0·v1의 저장된 답, 조회한 삼중항, 부분 그래프 비교 | 안 씀 |
| 검색 | 모든 노드를 이름과 별칭으로 찾고 이어진 관계와 원문 링크 보기. 기능을 찾으면 저장소, 파일, 이유, 한계를 함께 보여 줌 | 안 씀 |
| 질문하기: 준비된 질문 | 평가 때 저장한 v1의 답 18개와 조회한 삼중항, 이어진 길 보기. 저장한 뒤 그래프나 지시문이 바뀌면 그 사실을 알림 | 안 씀. 키 없이 봄 |
| 질문하기: 새 질문 | 에이전트가 그 자리에서 답함 | 방문자가 넣은 키로 질문마다 최대 2번 |

로컬에서 먼저 완성하고 같은 코드를 배포합니다.

## 폴더 구조
```text
repo-graphrag/
├── app.py                    # 데모 화면 실행
├── build_graph.py            # v0, v1 그래프 만들기 실행
├── visualize.py              # 전후 시각화 실행
├── agent.py                  # 터미널에서 에이전트 실행
├── evaluate.py               # 평가 지표 재기 실행
├── tools/                    # LLM 없이 도는 재사용 도구
│   ├── README.md             # 입력, 출력, 사용법
│   ├── collect_repos.py      # 공개 저장소 스냅샷
│   └── extract_relations.py  # 스냅샷 → 삼중항과 후보
├── src/repo_graph/
│   ├── domain/               # 노드·관계 정의와 검사. 외부 라이브러리를 모름
│   ├── graph/                # 그래프 조립, 조회, 개수 비교
│   ├── agent/                # State, 노드, LangGraph 조립
│   ├── evaluation/           # 지표 계산
│   ├── commands.py           # 맨 위 실행 파일이 부르는 명령
│   ├── llm/                  # LLM 연결. 약속(Protocol) 뒤에 둠
│   ├── viz/                  # 그래프 화면에 줄 데이터와 HTML. 그리는 스크립트는 web/static/graph.js
│   └── web/                  # 서버, 둘러보기 화면(static/), 결과 확인 화면(check.py)
├── data/
│   ├── repos.json            # 허용 목록과 고정 SHA
│   ├── snapshot/             # 언어, 의존성, 파일 경로. 문서 원문은 넣지 않음
│   ├── tech_names.json       # 기술 이름 합치기와 빼기 규칙
│   ├── aliases.json          # 노드의 별칭
│   ├── implementations.json  # 구현 사례의 설명, 한계, 파일, 문서
│   ├── profiles.json         # 사람이 정한 값, 근거, 확인 여부
│   ├── triples.json
│   └── checks.json           # 확인 문항과 정답
├── output/                   # 전후 HTML, 화면 캡처, evaluation/의 평가 결과
├── tests/
├── docs/
├── pyproject.toml, uv.lock
├── render.yaml               # Render 배포 설정. 비밀값 없음
├── .env.example
├── README.md
└── REPORT.md                 # 한 편으로 읽는 보고서
```

### 지킬 것
- 맨 위의 실행 파일 5개는 **얇게** 둡니다. 인자를 받아 `src/`를 부르기만 합니다.
- `tools/`는 `src/`를 가져오지 않고, 둘은 `data/`의 JSON 형식으로만 만납니다. 그래서 `tools/`만 다른 프로젝트로 옮길 수 있습니다.
- `domain`은 `networkx`, LangGraph, LLM SDK를 모릅니다.
