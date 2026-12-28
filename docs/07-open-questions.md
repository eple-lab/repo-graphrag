# 열린 질문

| 번호 | 정할 것 | 추천 | 이유 |
| --- | --- | --- | --- |
| Q-03 | 에이전트가 쓸 LLM은? | 하나로 시작하고 `llm/` 뒤에 둔다 | 전후 비교에는 같은 모델이 필요하다. 가격은 정하기 전에 확인한다 |
| Q-05 | 어디에 배포할까? ([D-0006](decisions/0006-deploy-demo.md)) | Streamlit을 돌려 주는 호스팅 | 에이전트까지 한 주소에서 보여 줄 수 있다. 무료 조건은 확인이 필요하다 |
| Q-06 | 평가 지표와 목표 값을 이대로 할까? 일반 RAG와도 비교할까? ([평가 지표](08-evaluation.md)) | 둘 다 한다 | 비교 대상이 있어야 그래프를 쓴 효과를 말할 수 있다 |
| Q-07 | 아키텍처 8종과 시작 저장소 4개의 값을 이대로 할까? ([저장소별 값](03-graph-schema.md#저장소별-값-제안)) | 이대로 한다 | 원문에서 근거를 확인했다 |

## 닫은 질문
| 번호 | 답 |
| --- | --- |
| Q-01 스키마 | 결정이 아니라 기술·아키텍처를 메인으로 한다 ([D-0007](decisions/0007-portfolio-schema.md)) |
| Q-02 시작 저장소 | discord-newsletter, cue-route, healing-forest-trip, json-viewer ([D-0001](decisions/0001-start-small.md)) |
| Q-04 폴더 구조 | 제안한 구조로 한다 ([D-0004](decisions/0004-project-structure.md)) |
| 데모 배포 여부 | 배포한다 ([D-0006](decisions/0006-deploy-demo.md)) |
