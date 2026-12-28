# 열린 질문

| 번호 | 정할 것 | 추천 | 이유 |
| --- | --- | --- | --- |
| Q-06 | 평가 지표와 목표 값을 이대로 할까? 일반 RAG와도 비교할까? ([평가 지표](08-evaluation.md)) | 둘 다 한다 | 비교 대상이 있어야 그래프를 쓴 효과를 말할 수 있다 |
| Q-08 | 저장소 생성일과 마지막 push 날짜를 속성으로 넣을까? | 넣는다 | "최근에 만든 에이전트 프로젝트는?"처럼 시기로 거를 수 있다. 노드로 만들면 뜻이 약한 연결이 생기므로 속성으로만 둔다 |
| Q-11 | LLM 제공자 바꾸기는 어디를 먼저 볼까? ([구현 사례 층](03-graph-schema.md#구현-사례-층)) | discord-newsletter | 제공자를 고르는 코드가 `factory.py` 하나에 모여 있고 결정 문서도 있다. 인젝션 방어는 discord-newsletter로 정했다 |

## 닫은 질문
| 번호 | 답 |
| --- | --- |
| Q-01 스키마 | 결정이 아니라 기술·아키텍처를 메인으로 한다 ([D-0007](decisions/0007-portfolio-schema.md)) |
| Q-02 시작 저장소 | discord-newsletter, cue-route, healing-forest-trip, json-viewer ([D-0001](decisions/0001-start-small.md)) |
| Q-03 LLM | Gemini, Claude, OpenCode를 설정으로 바꿔 쓴다 ([D-0008](decisions/0008-llm-providers.md)) |
| Q-04 폴더 구조 | 제안한 구조로 한다 ([D-0004](decisions/0004-project-structure.md)) |
| Q-05 배포할 곳 | Render. 준비된 질문은 그냥 보여 주고, 새 질문일 경우 방문자의 키를 받는다 ([D-0006](decisions/0006-deploy-demo.md)) |
| Q-07 저장소별 값 | 제안대로 확정한다 ([D-0007](decisions/0007-portfolio-schema.md)) |
| Q-09 새 노드의 값 | 제안대로 확정한다 ([D-0009](decisions/0009-more-nodes-and-aliases.md)) |
| Q-10 구현 사례 노드 | 더한다. 상세 층으로 나눈다 ([D-0010](decisions/0010-implementation-layer.md)) |
| 데모 배포 여부 | 배포한다 ([D-0006](decisions/0006-deploy-demo.md)) |
