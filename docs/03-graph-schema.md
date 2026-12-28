# 그래프 스키마

방향은 확정, 아키텍처 목록과 저장소별 값은 확인 대기입니다 ([D-0007](decisions/0007-portfolio-schema.md)).

## 그래프에 던질 질문
| 질문 | 따라갈 관계와 속성 | v0으로 답할 수 있나 |
| --- | --- | --- |
| LangGraph를 쓰는 프로젝트는? | `USES_TECH` | 예 |
| 두 프로젝트를 잇는 프로젝트는? | `USES_TECH` 여러 번 | 예 |
| 에이전트이면서 화면까지 갖춘 프로젝트는? | `HAS_ARCHITECTURE` 두 번 | 아니요 |
| 3D와 React를 함께 쓰는 프로젝트는? | `uses_3d`, `USES_TECH` | 표시가 없어 짐작만 |
| 에이전트 프로젝트들이 함께 쓰는 기술은? | `uses_agent`, `USES_TECH` | 아니요 |

v0은 "어떤 패키지가 설치돼 있나"만 압니다. "무엇을 어떤 구조로 만들었나"에 답하려면 아키텍처와 속성이 필요합니다. 이것이 스키마를 바꾸는 이유입니다.

## v0: 바꾸기 전
| 관계 | 뽑는 곳 |
| --- | --- |
| `(Repo)-[USES_LANGUAGE]->(Language)` | GitHub 언어 API |
| `(Repo)-[DEPENDS_ON]->(Library)` | `pyproject.toml`, `package.json`의 실행 의존성 이름 그대로 |

## v1: 바꾼 후
| 변경 | 내용 | 만드는 방법 |
| --- | --- | --- |
| 정리 | `Library` → `Tech`, `(Repo)-[USES_TECH]->(Tech)` | 코드와 이름표. 같은 기술은 합치고 보조 도구는 뺀다 |
| 추가 | `(Repo)-[HAS_ARCHITECTURE]->(Architecture)` | 코드가 근거와 후보를 내고 eple이 확인 |
| 추가 | `Repo.uses_agent`, `Repo.uses_3d` 속성 | 위와 같음 |
| 뺌 | `Language` 노드 | 가장 많이 쓴 언어 하나만 `Repo.main_language` 속성으로 옮김 |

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
```

### 기술 이름 정리
| 규칙 | 시작 저장소의 예 |
| --- | --- |
| 같은 기술은 합친다 | `react`, `react-dom` → React / `socket.io`, `socket.io-client` → Socket.IO / `@react-three/fiber`, `@react-three/drei` → React Three Fiber |
| 설정 보조 도구는 뺀다 | `python-dotenv`, `cross-env` |
| 개발·테스트 도구는 뺀다 | 개발 의존성 전체. 확장할 때는 실행 의존성에 적힌 `pytest`도 뺀다 |

이름표에 없는 패키지는 버리지 않고 원래 이름으로 넣은 뒤 목록으로 알립니다.

### 아키텍처 목록 (제안)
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

### 저장소별 값 (제안)
| 저장소 | 아키텍처 | Agent | 3D | 주요 언어 | 근거 |
| --- | --- | --- | --- | --- | --- |
| discord-newsletter | 에이전트 워크플로, 계층 분리, 예약 실행 | 예 | 아니요 | Python | README의 구조도와 특징, `src/newsletter/`의 폴더, `daily.yml` |
| cue-route | 에이전트 워크플로, 풀스택 웹 | 예 | 아니요 | Python | `docs/02-architecture.md`, `server.py`, `web/package.json` |
| healing-forest-trip | 풀스택 웹, 실시간 통신 | 아니요 | 예 | TypeScript | `docs/04-architecture.md`, `three`와 `socket.io` 의존성 |
| json-viewer | 브라우저 전용 웹 | 아니요 | 아니요 | JavaScript | README의 "브라우저에서만 동작" |

README의 낱말 수로는 Agent와 3D 여부를 정하지 않습니다. 예를 들어 `pack-flow` README에는 agent가 8번 나오지만, 그것만으로 에이전트 프로젝트인지 알 수 없습니다.

## 부가 관계: 계보
`(Repo)-[DERIVED_FROM]->(Repo)`는 README에 출발한 저장소가 적힌 곳에만 붙입니다. 25개 가운데 결정 문서가 있는 저장소는 6개뿐이라 결정은 노드로 만들지 않습니다. 시작 저장소에는 해당하는 관계가 없고, 확장할 때 `drama-newsletter → discord-newsletter`가 들어옵니다. 메인 그래프의 개수와 지표에는 넣지 않습니다.

## 뺀 것의 대가
언어 노드는 뜻이 약한 연결을 만듭니다. v0에서는 `json-viewer`와 `discord-newsletter`가 `CSS → cue-route → LangGraph`를 거쳐 이어진 것처럼 보입니다. 둘 다 CSS나 LangGraph를 같이 쓰는 사이가 아닙니다.

대가는 **주요 언어가 아닌 언어를 잃는 것**입니다. JavaScript가 들어 있는 시작 저장소는 3개지만, v1에서는 주요 언어가 JavaScript인 `json-viewer`만 찾습니다. C-09로 실제 영향을 확인합니다.

이름을 합치면서 `react-dom` 같은 정확한 패키지 이름으로도 찾을 수 없게 됩니다. 검색 화면에서는 합치기 전 이름을 별칭으로 받아 이 문제를 줄입니다.

## 기대 개수
공개 저장소의 의존성 파일과 언어 API로 계산한 값입니다. 아키텍처는 위의 제안 값을 그대로 썼습니다.

| | v0 | v1 | 변화 |
| --- | ---: | ---: | ---: |
| Repo | 4 | 4 | 0 |
| Language | 7 | 0 | -7 |
| Library → Tech | 22 | 17 | -5 |
| Architecture | 0 | 6 | +6 |
| **노드 합계** | **33** | **27** | **-6** |
| USES_LANGUAGE | 14 | 0 | -14 |
| DEPENDS_ON → USES_TECH | 29 | 22 | -7 |
| HAS_ARCHITECTURE | 0 | 8 | +8 |
| **관계 합계** | **43** | **30** | **-13** |

그래프는 작아지지만 답할 수 있는 질문은 늘어납니다. 개수가 많다고 좋은 그래프는 아닙니다.

## 시각화 비교 조건
| 조건 | 값 |
| --- | --- |
| 시작 노드 | `cue-route` |
| 반경 | 2 (방향 무시) |
| 노드 상한 | 60. 두 그래프 모두 전체가 60개보다 적어 잘리지 않는다 |
| 배치 시드, 화면 크기, 노드 색 | v0과 v1이 같음 |
| 바뀐 관계 | 색과 두께로 구분 |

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
`method`는 `code`(코드로 뽑음)와 `confirmed`(후보를 사람이 확인함) 가운데 하나입니다. 속성에도 같은 `source`와 `method`를 붙입니다.
