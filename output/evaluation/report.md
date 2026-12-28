# 평가 결과

`evaluate.py`가 만든 표입니다. 모델 `gemini-3.5-flash-lite`, 시작 2026-12-28 16:25, 실행 1번.

## 지표 평균
괄호는 잰 문항 수입니다.

| 지표 | v0 | v1 |
| --- | ---: | ---: |
| ① 기준 사실 커버리지 | 0.527 (11) | 0.939 (11) |
| ② 시작 노드 정확도 | 0.800 (5) | 0.917 (12) |
| ② 관계 선택 정확도 | 0.800 (5) | 0.833 (12) |
| ② Context Recall | 0.364 (11) | 0.876 (11) |
| ② Context Precision | 0.409 (11) | 0.845 (11) |
| ② 여러 단계 경로 성공률 | 0.200 (5) | 0.800 (5) |
| ③ 답변 F1 | 0.333 (11) | 0.955 (11) |
| ③ 충실도 (검사 전) | 1.000 (5) | 1.000 (11) |
| ③ 거절 정확도 | 0.500 (2) | 1.000 (2) |
| ③ 제외 조건 정확도 | 해당 없음 | 1.000 (2) |

## 사용량

| | v0 | v1 |
| --- | ---: | ---: |
| 모델 호출 | 20 | 24 |
| 입력 토큰 | 8,153 | 14,668 |
| 출력 토큰 | 1,236 | 2,017 |

## 문항별

| 문항 | 그래프 | Recall | Precision | 답변 F1 | 거절 | 멈춘 곳 | 답 |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| C-01 | v0 | 1.00 | 1.00 | 1.00 |  |  | LangGraph를 사용하는 프로젝트는 cue-route와 discord-newsletter입니다. |
| C-01 | v1 | 1.00 | 1.00 | 1.00 |  |  | LangGraph를 사용하는 프로젝트는 cue-route와 discord-newsletter입니다. |
| C-02 | v0 | 1.00 | 1.00 | 1.00 |  |  | cue-route와 healing-forest-trip이 함께 쓰는 기술은 react와 react-dom입니다. |
| C-02 | v1 | 1.00 | 1.00 | 1.00 |  |  | cue-route와 healing-forest-trip이 함께 쓰는 기술은 React입니다. |
| C-03 | v0 |  |  |  | 0.00 |  | 프로젝트 그래프에 따르면 json-viewer와 discord-newsletter는 cue-route를 거쳐 CSS, HTML, JavaScript 및 google-genai 등의 기술이나 구조로 이어진다고 확인되었습니다. |
| C-03 | v1 |  |  |  | 1.00 | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-04 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-04 | v1 | 0.80 | 0.67 | 1.00 |  |  | discord-newsletter와 healing-forest-trip을 기술로 잇는 프로젝트는 cue-route입니다. |
| C-05 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-05 | v1 | 1.00 | 0.33 | 1.00 |  |  | 에이전트 워크플로이면서 풀스택 웹인 프로젝트는 cue-route입니다. |
| C-06 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-06 | v1 | 1.00 | 1.00 | 1.00 |  |  | discord-newsletter 프로젝트의 아키텍처는 계층 분리, 에이전트 워크플로, 예약 실행으로 구성되어 있습니다. |
| C-07 | v0 | 0.50 | 0.50 | 0.00 |  | declined | 찾은 사실만으로는 답할 수 없습니다. 확인하지 못한 조건: 3D. |
| C-07 | v1 | 0.50 | 1.00 | 1.00 |  |  | 3D와 React를 함께 쓰는 프로젝트는 healing-forest-trip이며, React 조건은 확인하지 못했습니다. |
| C-08 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-08 | v1 | 1.00 | 1.00 | 1.00 |  |  | 에이전트 프로젝트들이 공통으로 쓰는 기술은 Google GenAI SDK, LangGraph, OpenAI SDK, Pydantic입니다. |
| C-09 | v0 | 1.00 | 1.00 | 1.00 |  |  | JavaScript가 들어 있는 프로젝트는 cue-route, healing-forest-trip, json-viewer입니다. |
| C-09 | v1 | 0.33 | 1.00 | 0.50 |  |  | JavaScript가 들어 있는 프로젝트는 json-viewer입니다. |
| C-10 | v0 | 0.50 | 1.00 | 0.67 |  |  | React를 사용하는 프로젝트는 cue-route와 healing-forest-trip입니다만, 3D 사용 여부는 확인하지 못했습니다. |
| C-10 | v1 | 1.00 | 0.50 | 1.00 |  |  | React를 사용하지만 3D는 사용하지 않는 프로젝트는 cue-route입니다. |
| C-11 | v0 | 0.00 | 0.00 | 0.00 |  | declined | 찾은 사실만으로는 답할 수 없습니다. 확인하지 못한 조건: 평가지표, 에이전트 프로젝트. |
| C-11 | v1 | 1.00 | 0.80 | 1.00 |  |  | 평가지표를 쓰지 않는 에이전트 프로젝트는 discord-newsletter입니다. |
| C-12 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-12 | v1 | 1.00 | 1.00 | 1.00 |  |  | 프롬프트 인젝션 방어는 discord-newsletter 프로젝트의 discord-newsletter/src/newsletter/security/audit_log.py, discord-newsletter/src/newsletter/security/hidden_text.py, discord-newsletter/src/newsletter/security/patterns.py 파일들과 cue-route 프로젝트의 cue-route/src/cue_route/injection.py, cue-route/src/cue_route/llm/base.py 파일들에 있으며, 이유는 discord-newsletter/docs/decisions/0006-prompt-injection-defense.md와 cue-route/docs/05-security.md에 적혀 있습니다. |
| S-01 | v0 |  |  |  | 1.00 | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| S-01 | v1 |  |  |  | 1.00 | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
