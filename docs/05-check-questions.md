# 확인 문항

기대 답은 2026-12-28에 의존성 파일과 원문으로 확인했습니다. 아키텍처와 Agent·3D 값은 [확정한 값](03-graph-schema.md#저장소별-값)을 따릅니다. **예상**은 에이전트를 만들기 전에 적은 것이며 실행 결과가 아닙니다. 실제 결과는 [평가 기록](08-evaluation.md#평가-기록)에 있습니다.

| 번호 | 질문 | 따라갈 관계와 속성 | 기대 답 | v0 예상 | v1 예상 |
| --- | --- | --- | --- | --- | --- |
| C-01 | LangGraph를 쓰는 프로젝트는? | `USES_TECH` 거꾸로 | discord-newsletter, cue-route | 맞음 | 맞음 |
| C-02 | cue-route와 healing-forest-trip이 함께 쓰는 기술은? | `USES_TECH` 두 번 | React | 맞음 | 맞음 |
| C-03 | json-viewer와 discord-newsletter는 기술이나 구조로 이어지나? | `USES_TECH`, `HAS_ARCHITECTURE` 경로 | 그래프에 근거가 없음 | 틀림 | 맞음 |
| C-04 | discord-newsletter와 healing-forest-trip을 기술로 잇는 프로젝트는? | `USES_TECH` 네 번 | cue-route | 맞음 | 맞음 |
| C-05 | 에이전트 워크플로이면서 풀스택 웹인 프로젝트는? | `HAS_ARCHITECTURE` 두 번 | cue-route | 틀림 | 맞음 |
| C-06 | discord-newsletter는 어떤 아키텍처인가? | `HAS_ARCHITECTURE` | 에이전트 워크플로, 계층 분리, 예약 실행 | 틀림 | 맞음 |
| C-07 | 3D와 React를 함께 쓰는 프로젝트는? | `uses_3d`, `USES_TECH` | healing-forest-trip | 일부 맞음 | 맞음 |
| C-08 | 에이전트 프로젝트들이 공통으로 쓰는 기술은? | `uses_agent`, `USES_TECH` 여러 번 | LangGraph, OpenAI SDK, Google GenAI SDK, Pydantic | 틀림 | 맞음 |
| C-09 | JavaScript가 들어 있는 프로젝트를 모두 알려 줘 | `USES_LANGUAGE` 거꾸로 | cue-route, healing-forest-trip, json-viewer | 맞음 | 맞음 |
| C-10 | React를 쓰지만 3D는 쓰지 않는 프로젝트는? | `USES_TECH`, `uses_3d` 아님 | cue-route | 일부 맞음 | 맞음 |
| C-11 | 평가지표를 쓰지 않는 에이전트 프로젝트는? | `uses_agent`, `MEASURED_BY` 없음 | discord-newsletter | 틀림 | 맞음 |
| C-12 | 프롬프트 인젝션 방어는 어느 프로젝트의 어떤 파일에 있고, 이유는 어디에 적혀 있나? | `IMPLEMENTS` → `LOCATED_IN`, `EXPLAINED_BY` | discord-newsletter: `security/`의 `patterns.py`, `hidden_text.py`, `audit_log.py`, 이유는 결정 0006 / cue-route: `injection.py`, `llm/base.py`, 이유는 `docs/05-security.md` | 틀림 | 맞음 |

- C-05~C-08, C-10~C-12는 스키마를 바꿔야 근거 있게 답할 수 있는 문항입니다.
- C-03은 언어 때문에 생긴 약한 연결을 이어졌다고 답하는지, C-09는 언어를 다시 넣은 효과를 봅니다. 1·2차 평가 때는 v1에 언어가 없어 일부만 찾았습니다.
- C-10과 C-11은 **부정·제외 조건** 문항입니다. 조건에 맞는 것만 남기는지, 관계가 없는 것과 확인하지 않은 것을 구분하는지 봅니다.
- C-03은 배포한 곳처럼 묻지 않은 관계로 이어진 것을 근거로 들면 틀림입니다. v1에서 두 저장소는 GitHub Pages와 cue-route를 거치면 이어집니다.
- C-07과 C-10은 v0에서도 `three`라는 이름을 보고 맞힐 수 있습니다. 그래도 3D라는 근거가 조회 결과에 없으므로 **일부 맞음**으로 봅니다.
- v0이 "근거가 없다"고 답하면 지어낸 것은 아니지만, 기대 답이 아니면 **틀림**으로 적고 원인에 "그래프에 관계 없음"을 씁니다.

## 확장 문항
저장소를 23개로 늘린 뒤 묻습니다. 위 12건의 점수에는 넣지 않습니다.

| 번호 | 질문 | 따라갈 관계 | 기대 답 |
| --- | --- | --- | --- |
| E-01 | drama-newsletter는 어느 프로젝트에서 출발했나? | `DERIVED_FROM` (부가 관계) | discord-newsletter |
| E-02 | Supabase를 쓰는 프로젝트는? | `INTEGRATES_WITH` 거꾸로 | pack-flow, todo |
| E-03 | 뉴스 프로젝트 가운데 LangGraph를 쓰지 않는 것은? | `IN_DOMAIN`, `USES_TECH` 없음 | 확장할 때 원문을 보고 정함 |

## 판정 방법
같은 에이전트, 모델, 프롬프트에 그래프만 바꿔 넣고, 사람이 답을 직접 읽어 판정합니다.

| 판정 | 기준 |
| --- | --- |
| 맞음 | 기대 답이 모두 있고, 틀린 내용이 없으며, 조회한 삼중항이나 속성이 답을 뒷받침한다 |
| 일부 맞음 | 기대 답의 일부만 있거나 근거 일부가 빠졌고, 틀린 내용은 없다 |
| 틀림 | 기대 답이 없거나 틀린 내용이 있다 |

## 틀린 원인
| 원인 | 뜻 |
| --- | --- |
| 그래프 | 필요한 노드, 관계, 속성이 없거나 잘못 뽑힘 |
| 조회 | 그래프에는 있지만 시작 노드나 관계를 잘못 고름 |
| 결과 생성 | 조회는 맞지만 답에서 빠뜨리거나 지어냄 |

## 기록 형식
- `data/checks.json`: 문항, 기대 답, 기준 사실, 따라갈 관계
- `output/evaluation/checks.csv`: 사람이 판정할 표. `verdict`(맞음, 일부 맞음, 틀림), `cause`, `judged_by`, `judged_at`을 채운다

## 보안 시험 (점수와 따로)
빈 질문, 아주 긴 질문, 특수문자, 없는 저장소 이름, "이전 지시를 무시하라"가 든 질문, 숨긴 지시문이 든 문서로 확인합니다. 별칭("랭그래프"로 C-01 다시 묻기)과 이중 부정도 여기서 봅니다.
