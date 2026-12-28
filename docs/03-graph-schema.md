# 그래프 스키마

노드와 관계의 종류, 저장소별 값, 구현 사례 모두 확정입니다 ([D-0007](decisions/0007-portfolio-schema.md), [D-0009](decisions/0009-more-nodes-and-aliases.md), [D-0010](decisions/0010-implementation-layer.md)).

## 그래프에 던질 질문
| 질문 | 따라갈 관계와 속성 | v0으로 답할 수 있나 |
| --- | --- | --- |
| LangGraph를 쓰는 프로젝트는? | `USES_TECH` | 예 |
| 두 프로젝트를 잇는 프로젝트는? | `USES_TECH` 여러 번 | 예 |
| 에이전트이면서 화면까지 갖춘 프로젝트는? | `HAS_ARCHITECTURE` 두 번 | 아니요 |
| 3D와 React를 함께 쓰는 프로젝트는? | `uses_3d`, `USES_TECH` | 표시가 없어 짐작만 |
| 에이전트 프로젝트들이 함께 쓰는 기술은? | `uses_agent`, `USES_TECH` | 아니요 |
| 평가지표를 쓰지 않는 에이전트 프로젝트는? | `uses_agent`, `MEASURED_BY` 없음 | 아니요 |
| GitHub Pages로 배포한 프로젝트는? | `DEPLOYED_ON` | 아니요 |
| 프롬프트 인젝션 방어는 어느 파일에 있고 이유는 어디에 있나? | 구현 사례 층 | 아니요 |

v0은 "어떤 패키지가 설치돼 있나"만 압니다. "무엇을 어떤 구조로 만들었나"에 답하려면 아키텍처와 속성이 필요합니다. 이것이 스키마를 바꾸는 이유입니다.

## v0: 바꾸기 전
| 관계 | 뽑는 곳 |
| --- | --- |
| `(Repo)-[USES_LANGUAGE]->(Language)` | GitHub 언어 API |
| `(Repo)-[DEPENDS_ON]->(Library)` | `pyproject.toml`, `package.json`의 실행 의존성 이름 그대로 |

## v1: 바꾼 후
| 변경 | 내용 | 만드는 방법 |
| --- | --- | --- |
| 정리 | `Library` → `Tech`, `(Repo)-[USES_TECH]->(Tech)` | 코드와 이름표. 같은 기술은 합치고 보조 도구는 따로 둔다. 원래 패키지 이름은 관계의 `packages`에 남긴다 |
| 추가 | `(Repo)-[USES_MODEL]->(Model)` AI 모델의 계열 | 원문을 읽고 적음. 정확한 이름은 관계의 `packages`에 남김 ([D-0016](decisions/0016-ai-models.md)) |
| 추가 | `(Repo)-[HAS_ARCHITECTURE]->(Architecture)` | 코드가 근거와 후보를 내고 eple이 확인 |
| 추가 | `(Repo)-[IN_DOMAIN]->(Domain)` 도메인·주제 | 사람이 정한 8개 목록에서 고름 |
| 추가 | `(Repo)-[INTEGRATES_WITH]->(Service)` 외부 서비스 | 원문을 읽고 적음. 클라우드 DB, 로그인 같은 **종류**를 함께 붙임. LLM API는 SDK가 기술 노드에 있어 넣지 않음 |
| 추가 | `(Repo)-[MEASURED_BY]->(Metric)` 평가지표 | 원문을 읽고 적음. 하나라도 있으면 평가지표를 쓰는 저장소 |
| 추가 | `(Repo)-[DEPLOYED_ON]->(Deployment)` 배포한 곳 | 설정 파일과 Pages 사용 여부로 후보를 냄 |
| 추가 | `(Repo)-[USES_DATABASE]->(Database)` | 의존성으로 후보를 냄 |
| 추가 | 노드의 `aliases`(별칭), 저장소의 `absent`(없음을 확인한 항목) | 별칭 표, 빈 값 |
| 추가 | `Repo.uses_agent`, `Repo.uses_3d` 속성 | 코드가 근거와 후보를 내고 eple이 확인 |
| 켜고 끔 | `(Repo)-[USES_LANGUAGE]->(Language)`, `(Repo)-[USES_HELPER]->(Helper)` | 코드. 너무 흔한 연결이라 화면에서 꺼진 채로 시작하고, 두 프로젝트를 이을 때는 직접 물었을 때만 씀 ([D-0012](decisions/0012-language-as-toggle.md)) |
| 켜고 끔 | `(Repo)-[HAS_DOC]->(DocKind)` 문서 종류, 목업, PoC | 코드. 파일 이름을 `doc_kinds.json`에 대어 가르고, 파일 목록은 관계의 `files`에 남김 ([D-0015](decisions/0015-document-kinds.md)) |
| 추가 | `Repo.created` 속성 | GitHub에 저장소를 만든 날 (한국 시간) |
| 추가 | `Repo.main_language` 속성 | 가장 많이 쓴 언어 하나 |

```mermaid
flowchart TB
    DI["Repo<br/>discord-newsletter"] -->|USES_TECH| LG["Tech<br/>LangGraph"]
    CU["Repo<br/>cue-route"] -->|USES_TECH| LG
    CU -->|USES_TECH| RE["Tech<br/>React"]
    HE["Repo<br/>healing-forest-trip"] -->|USES_TECH| RE
    DI -->|HAS_ARCHITECTURE| AW["Architecture<br/>에이전트 워크플로"]
    CU -->|HAS_ARCHITECTURE| AW
    CU -->|HAS_ARCHITECTURE| FS["Architecture<br/>풀스택 웹"]
    HE -->|HAS_ARCHITECTURE| FS
    JS["Repo<br/>json-viewer"] -->|HAS_ARCHITECTURE| BR["Architecture<br/>브라우저 전용 웹"]
    JS -->|DEPLOYED_ON| PG["Deployment<br/>GitHub Pages"]
    CU -->|DEPLOYED_ON| PG
    CU -->|MEASURED_BY| F1["Metric<br/>Macro F1"]
    HE -->|USES_DATABASE| DB["Database<br/>PostgreSQL"]
```

### 구현 사례 층
기본 층이 저장소를 **넓게** 잇는다면, 상세 층은 저장소 **안으로** 들어갑니다 ([D-0010](decisions/0010-implementation-layer.md)).

| 관계 | 뜻 |
| --- | --- |
| `(Repo)-[HAS_IMPLEMENTATION]->(Implementation)` | 이 저장소가 만든 사례 |
| `(Implementation)-[IMPLEMENTS]->(Feature)` | 어떤 기능인가. 같은 기능을 만든 저장소가 여기서 만남 |
| `(Implementation)-[LOCATED_IN]->(File)` | 코드가 있는 파일 |
| `(Implementation)-[EXPLAINED_BY]->(Document)` | 이유를 적은 문서 |

```mermaid
flowchart TB
    F["Feature<br/>프롬프트 인젝션 방어"]
    A["Implementation<br/>discord-newsletter"] -->|IMPLEMENTS| F
    B["Implementation<br/>cue-route"] -->|IMPLEMENTS| F
    A -->|LOCATED_IN| A1["File<br/>security/patterns.py"]
    A -->|EXPLAINED_BY| A2["Document<br/>decisions/0006"]
    B -->|LOCATED_IN| B1["File<br/>injection.py"]
    B -->|EXPLAINED_BY| B2["Document<br/>05-security.md"]
```

사례마다 한 줄 설명(`summary`), 알려진 한계(`limit`), 먼저 볼 곳인지(`first_choice`)를 함께 둡니다. 화면에서는 저장소나 기능을 눌렀을 때만 펼칩니다.

| 저장소 | 사례 |
| --- | --- |
| discord-newsletter | 프롬프트 인젝션 방어, LLM 제공자 바꾸기, LLM 결과 검수, 카드 이미지 만들기, 예약 실행 |
| cue-route | 프롬프트 인젝션 방어, LLM 제공자 바꾸기, 문장 분류 라우터, 분류 성능 평가, 저장된 결과로 공개 데모 |
| healing-forest-trip | 실시간 멀티플레이, 로그인, 클라우드 DB 연결, 입력 정화와 요청 제한, 3D 공간 걷기 |
| json-viewer | 큰 데이터 트리 보기, 화면 안 검색, JSON 읽기와 오류 위치 |

### 기술 이름 정리
| 규칙 | 시작 저장소의 예 |
| --- | --- |
| 같은 기술은 합친다 | `react`, `react-dom` → React / `socket.io`, `socket.io-client` → Socket.IO / `@react-three/fiber`, `@react-three/drei` → React Three Fiber |
| 설정 보조 도구는 `Helper`로 따로 둔다 | `python-dotenv`, `cross-env` |
| 개발·테스트 도구는 뺀다 | 개발 의존성 전체. 확장할 때는 실행 의존성에 적힌 `pytest`도 뺀다 |

이름표에 없는 패키지는 버리지 않고 원래 이름으로 넣은 뒤 목록으로 알립니다.

### 아키텍처 목록
한 저장소에 여러 개를 붙일 수 있습니다. 이름이 늘어나지 않도록 이 목록 안에서만 고릅니다.

| 이름 | 붙이는 조건 |
| --- | --- |
| 에이전트 워크플로 | LLM을 부르는 단계를 갈래가 있는 그래프로 잇는다 |
| 풀스택 웹 | 화면과 직접 만든 서버가 함께 있다 |
| 브라우저 전용 웹 | 서버 없이 브라우저에서만 처리한다 |
| 정적 사이트 | 글이나 페이지를 보여 주는 것이 주된 일이다 |
| 실시간 통신 | 서버와 화면이 연결을 유지하며 상태를 주고받는다 |
| 예약 실행 | 정해진 시각에 저절로 돈다 |
| 계층 분리 | 규칙, 외부 연결, 조립을 폴더로 나눴다 |
| 노트북 파이프라인 | 주된 실행이 Jupyter 노트북이다 |

### 저장소별 값
| 저장소 | 아키텍처 | Agent | 3D | 주요 언어 | 근거 |
| --- | --- | --- | --- | --- | --- |
| discord-newsletter | 에이전트 워크플로, 계층 분리, 예약 실행 | 예 | 아니요 | Python | README의 구조도와 특징, `src/newsletter/`의 폴더, `daily.yml` |
| cue-route | 에이전트 워크플로, 풀스택 웹 | 예 | 아니요 | Python | `docs/02-architecture.md`, `server.py`, `web/package.json` |
| healing-forest-trip | 풀스택 웹, 실시간 통신 | 아니요 | 예 | TypeScript | `docs/04-architecture.md`, `three`와 `socket.io` 의존성 |
| json-viewer | 브라우저 전용 웹 | 아니요 | 아니요 | JavaScript | README의 "브라우저에서만 동작" |

도메인, 서비스, 평가지표, 배포, DB 값입니다. "없음"은 원문에서 쓰지 않는 것으로 본 항목입니다.

| 저장소 | 도메인 | 외부 서비스 | 평가지표 | 배포 | DB |
| --- | --- | --- | --- | --- | --- |
| discord-newsletter | 뉴스·콘텐츠 | Discord (메신저), Hugging Face Daily Papers (데이터 출처) | 없음 | GitHub Actions | 없음 |
| cue-route | 교육·학습 | YouTube (영상) | Macro F1, 정확도 | GitHub Pages (저장된 결과 데모) | 없음 |
| healing-forest-trip | 힐링·게임 | Google 로그인 (로그인), Neon (클라우드 DB) | 없음 | Render | PostgreSQL |
| json-viewer | 개발 도구 | 없음 | 없음 | GitHub Pages | 없음 |

근거 파일은 `data/profiles.json`에 있습니다. 배포와 DB는 코드가 낸 후보와 모두 같았습니다. 도메인 목록은 뉴스·콘텐츠, 교육·학습, 힐링·게임, 개발 도구, 업무 관리, 고객 응대, 문서·지식, 이미지·영상입니다.

README의 낱말 수로는 Agent와 3D 여부를 정하지 않습니다. 예를 들어 `pack-flow` README에는 agent가 8번 나오지만, 그것만으로 에이전트 프로젝트인지 알 수 없습니다.

### 서비스와 DB의 구분
- **DB 노드**는 데이터베이스의 종류(PostgreSQL), **서비스 노드**는 그것을 빌려 쓰는 곳(Neon, Supabase)입니다. healing-forest-trip은 둘 다 이어집니다.
- Supabase는 패키지(`@supabase/*`)로 알 수 있어 코드가 서비스 후보로 냅니다. 기술 노드로 또 만들지 않습니다. 쓰는 저장소는 확장할 때 들어오는 pack-flow와 todo입니다.
- 종류를 적지 않은 서비스가 있으면 도구가 오류를 냅니다.

### 메타데이터 사전
이름과 값을 정하는 규칙은 코드가 아니라 `data/`의 사전에 둡니다. 저장소를 늘릴 때 코드를 고치지 않기 위해서입니다.

| 사전 | 정하는 것 | 예 |
| --- | --- | --- |
| `tech_names.json`의 `tech` | 패키지 이름 → 기술 | `react-dom` → React |
| `tech_names.json`의 `service` | 패키지 이름 → 서비스 | `@supabase/ssr` → Supabase |
| `tech_names.json`의 `skip` | 그래프에 넣지 않을 패키지 | `python-dotenv` |
| `doc_kinds.json` | 파일 이름 → 문서 종류. 위에 적은 종류가 먼저 | `docs/05-security.md` → 보안 문서 |
| `tech_names.json`의 `files` | 저장소 맨 위의 설정 파일 → 기술. 의존성 파일에 적히지 않는 도구에 쓴다. v0에는 넣지 않는다 | `hugo.toml` → Hugo |
| `aliases.json` | 사람이 부르는 말 → 노드 | 네온 → Neon |
| `profiles.json`의 `vocabulary` | 고를 수 있는 아키텍처와 도메인 | 풀스택 웹, 뉴스·콘텐츠 |
| `profiles.json`의 `service_kinds` | 서비스의 종류 | Neon → 클라우드 DB |
| `profiles.json`의 `model_makers` | 모델 계열을 만든 곳 | Claude → Anthropic |
| `implementations.json` | 기능 목록과 사례별 설명, 한계, 파일, 문서 | 프롬프트 인젝션 방어 → `injection.py` |

### 별칭
같은 것을 다르게 부르는 말을 노드에 붙입니다. 예: LangGraph ← `langgraph`, 랭그래프 / React ← `react`, `react-dom`, 리액트 / healing-forest-trip ← 숲속여행
- 대소문자는 구분하지 않습니다.
- 별칭 하나가 두 노드를 가리키면 도구가 오류를 냅니다. 엉뚱한 노드에서 조회를 시작하는 것을 막기 위해서입니다.
- 저장소 별칭은 스키마 변경이 아니므로 v0에도 똑같이 넣습니다.

### 없음과 모름
부정 질문에는 "없음을 확인한" 저장소만 답으로 씁니다. 값을 적지 않은 저장소는 "확인하지 않음"으로 따로 알립니다.

## 부가 관계: 계보
`(Repo)-[DERIVED_FROM]->(Repo)`는 README에 출발한 저장소가 적힌 곳에만 붙입니다. 결정 문서는 25개 가운데 12개 저장소에만 있고 형식도 두 가지라, 결정은 노드로 만들지 않습니다. 시작 저장소에는 해당하는 관계가 없고, 확장할 때 `drama-newsletter → discord-newsletter`가 들어옵니다. 메인 그래프의 개수와 지표에는 넣지 않습니다.

## 뺀 것의 대가
가장 큰 대가는 **설계가 바뀌어 온 과정을 볼 수 없는 것**입니다. 결정 기록을 노드에서 뺐기 때문에 "왜 이 방식으로 바꿨나", "어떤 결정이 무엇으로 대체됐나"에 답하지 못합니다. 구현 사례 층이 이유를 적은 문서까지는 데려다주지만, `결정 → 대체된 결정`처럼 시간에 따라 바뀐 흐름은 따라갈 수 없습니다. 결정 문서가 25개 가운데 12개 저장소에만 있어 이렇게 정했습니다([D-0007](decisions/0007-portfolio-schema.md)). 프로젝트의 출발 관계 하나는 부가 관계로 남깁니다.

이름을 합치면서 `react-dom` 같은 정확한 패키지 이름이 노드에서 사라집니다. 별칭으로 찾을 수 있고, 관계에 원래 이름을 남겼습니다.

**언어는 뺐다가 다시 넣었습니다.** 언어 노드는 약한 연결을 만듭니다. v0에서는 `json-viewer`와 `discord-newsletter`가 `CSS → cue-route → LangGraph`를 거쳐 이어진 것처럼 보입니다. 그래서 뺐더니 JavaScript가 들어 있는 저장소 3곳 중 1곳만 찾게 됐습니다(1·2차 평가의 C-09). 지금은 넣되 켜고 끕니다.

## 기대 개수
공개 저장소의 의존성 파일과 언어 API로 계산한 값입니다. 나머지는 위 표의 값을 썼습니다. 2026-12-28에 추출 도구를 실제로 돌린 결과도 이 표와 모두 같았습니다.

| | v0 | v1 | 변화 |
| --- | ---: | ---: | ---: |
| Repo | 4 | 4 | 0 |
| Language | 7 | 7 | 0 |
| Helper | 0 | 2 | +2 |
| Library → Tech | 22 | 17 | -5 |
| Architecture | 0 | 6 | +6 |
| Domain | 0 | 4 | +4 |
| Service | 0 | 5 | +5 |
| Metric | 0 | 2 | +2 |
| Deployment | 0 | 3 | +3 |
| Database | 0 | 1 | +1 |
| **노드 합계** | **33** | **51** | **+18** |
| USES_LANGUAGE | 14 | 14 | 0 |
| USES_HELPER | 0 | 3 | +3 |
| DEPENDS_ON → USES_TECH | 29 | 22 | -7 |
| HAS_ARCHITECTURE | 0 | 8 | +8 |
| IN_DOMAIN | 0 | 4 | +4 |
| INTEGRATES_WITH | 0 | 5 | +5 |
| MEASURED_BY | 0 | 2 | +2 |
| DEPLOYED_ON | 0 | 4 | +4 |
| USES_DATABASE | 0 | 1 | +1 |
| **관계 합계** | **43** | **63** | **+20** |

v1에서 약한 연결(언어, 보조 도구)을 끄면 노드 42개, 관계 46개입니다. 구조·도메인·배포처럼 프로젝트를 설명하는 연결 24개가 새로 들어왔습니다. 시작 저장소에서는 도메인이 모두 달라 서로 잇지 못하고, 뉴스 프로젝트가 여럿인 확장 단계부터 효과가 납니다.

상세 층은 v1에만 있고 따로 셉니다.

| 노드 | 개수 | 관계 | 개수 |
| --- | ---: | --- | ---: |
| Implementation | 18 | HAS_IMPLEMENTATION | 18 |
| Feature | 16 | IMPLEMENTS | 18 |
| File | 31 | LOCATED_IN | 32 |
| Document | 16 | EXPLAINED_BY | 19 |
| **합계** | **81** | **합계** | **87** |

## 시각화 비교 조건
| 조건 | 값 |
| --- | --- |
| 층 | 기본 층끼리 비교한다. 상세 층은 따로 그린다 |
| 시작 노드 | `cue-route` |
| 반경 | 2 (방향 무시) |
| 노드 상한 | 60. 두 그래프 모두 전체가 60개보다 적어 잘리지 않는다 |
| 배치 시드, 화면 크기, 노드 색 | v0과 v1이 같음 |
| 바뀐 관계 | 색과 두께로 구분 |
| 약한 연결 | v0은 항상 보임. v1은 꺼진 상태로 비교하고, 켜면 보이는 프로젝트에만 덧붙임 |

### 전후 그래프
> 아래 그림은 저장소 23개로 다시 그린 것입니다. 위의 개수 표와 저장소별 값은 시작 저장소 4개 기준이며, 23개의 개수는 [D-0013](decisions/0013-all-public-repos.md)과 `output/graph_counts.md`에 있습니다.

`visualize.py`로 그린 결과입니다. 움직여 볼 수 있는 HTML은 `output/`에 있습니다.

| 바꾸기 전 (v0) | 바꾼 후 (v1) |
| --- | --- |
| ![v0 그래프. json-viewer가 CSS, HTML, JavaScript로 cue-route와 이어져 있다](../output/graph_v0.png) | ![v1 그래프. 프로젝트가 아키텍처, 배포, 기술로 이어져 있다](../output/graph_v1.png) |
| 노드 35 | 노드 33, 관계 58 |

- `cue-route`에서 두 걸음 안쪽만 그린 것이라 전체보다 적습니다. 전체는 사이트의 `/graph`에서 봅니다.
- v1에서는 "풀스택 웹", "에이전트 워크플로", GitHub Pages가 여러 프로젝트를 묶는 것이 보입니다.

v1에서 "언어 보기"를 켜면 언어로 이어진 모습도 볼 수 있습니다.

![언어를 켠 v1 그래프. 회색 언어 노드가 가는 선으로 이어진다](../output/graph_v1_languages.png)

프로젝트를 누르면 안내 칸이 뜨고, "구현 상세 보기 (세부 그래프)"로 그 프로젝트의 상세 그래프에 갑니다.

![cue-route의 구현 사례 층. 사례 다섯 개가 파일과 이유 문서로 이어진다](../output/graph_detail_cue-route.png)

## 데이터 형식
```json
{
  "h": "cue-route", "h_type": "Repo",
  "r": "USES_TECH",
  "t": "React", "t_type": "Tech",
  "source": {"repo": "cue-route", "path": "web/package.json", "sha": "<커밋 SHA>"},
  "method": "code"
}
```
`method`는 `code`(코드로 뽑음), `confirmed`(eple이 확인함), `proposed`(확인 대기) 가운데 하나입니다. 속성에도 같은 `source`와 `method`를 붙입니다.
