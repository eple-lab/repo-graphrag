# 평가 결과

`evaluate.py`가 만든 표입니다. 모델 `gemini-3.5-flash-lite`, 시작 2026-12-29 01:18, 실행 1번.

## 지표 평균
괄호는 잰 문항 수입니다.

v0과 v1은 둘 다 돌린 문항만 평균 냈습니다. C-13~C-17은 v0에 없는 정보를 물어 v1에만 돌렸습니다.

| 지표 | v0 | v1 | v1만 있는 문항 |
| --- | ---: | ---: | ---: |
| ① 기준 사실 커버리지 | 0.523 (11) | 1.000 (11) | 1.000 (5) |
| ② 시작 노드 정확도 | 1.000 (5) | 1.000 (12) | 1.000 (5) |
| ② 관계 선택 정확도 | 1.000 (5) | 1.000 (12) | 1.000 (5) |
| ② Context Recall | 0.409 (11) | 1.000 (11) | 1.000 (5) |
| ② Context Precision | 0.369 (11) | 0.770 (11) | 0.733 (5) |
| ② 여러 단계 경로 성공률 | 0.400 (5) | 1.000 (5) | 해당 없음 |
| ③ 답변 F1 | 0.364 (11) | 0.941 (11) | 1.000 (5) |
| ③ 충실도 (검사 전) | 1.000 (4) | 1.000 (11) | 1.000 (5) |
| ③ 거절 정확도 | 1.000 (2) | 1.000 (2) | 해당 없음 |
| ③ 제외 조건 정확도 | 해당 없음 | 1.000 (2) | 1.000 (2) |

## 사용량

| | v0 | v1 |
| --- | ---: | ---: |
| 모델 호출 | 19 | 34 |
| 입력 토큰 | 10,373 | 36,797 |
| 출력 토큰 | 1,332 | 2,871 |

## 문항별

| 문항 | 그래프 | Recall | Precision | 답변 F1 | 거절 | 멈춘 곳 | 답 |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| C-01 | v0 | 1.00 | 1.00 | 1.00 |  |  | LangGraph를 쓰는 프로젝트는 cs-router-agent, cue-route, discord-newsletter, drama-newsletter입니다. |
| C-01 | v1 | 1.00 | 1.00 | 1.00 |  |  | LangGraph를 사용하는 프로젝트는 cs-router-agent, cue-route, discord-newsletter, drama-newsletter입니다. |
| C-02 | v0 | 1.00 | 1.00 | 1.00 |  |  | cue-route와 healing-forest-trip이 함께 쓰는 기술은 react와 react-dom입니다. |
| C-02 | v1 | 1.00 | 1.00 | 1.00 |  |  | cue-route와 healing-forest-trip이 함께 쓰는 기술은 React입니다. |
| C-03 | v0 |  |  |  | 1.00 | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-03 | v1 |  |  |  | 1.00 | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-04 | v0 | 1.00 | 0.86 | 1.00 |  |  | discord-newsletter와 healing-forest-trip을 기술로 잇는 프로젝트는 cue-route와 task-hive입니다. |
| C-04 | v1 | 1.00 | 1.00 | 1.00 |  |  | discord-newsletter와 healing-forest-trip을 기술로 잇는 프로젝트는 cue-route와 task-hive입니다. |
| C-05 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-05 | v1 | 1.00 | 0.09 | 1.00 |  |  | 에이전트 워크플로이면서 풀스택 웹인 프로젝트는 cue-route입니다. |
| C-06 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-06 | v1 | 1.00 | 1.00 | 1.00 |  |  | discord-newsletter의 아키텍처는 계층 분리, 에이전트 워크플로, 예약 실행입니다. |
| C-07 | v0 | 0.50 | 0.20 | 0.00 |  | declined | 찾은 사실만으로는 답할 수 없습니다. 확인하지 못한 조건: 3D. |
| C-07 | v1 | 1.00 | 0.14 | 1.00 |  |  | 3D와 React를 함께 쓰는 프로젝트는 healing-forest-trip입니다. |
| C-08 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-08 | v1 | 1.00 | 1.00 | 1.00 |  |  | 에이전트 워크플로 구조인 프로젝트들이 공통으로 쓰는 기술은 LangGraph, OpenAI SDK, Pydantic입니다. |
| C-09 | v0 | 1.00 | 1.00 | 1.00 |  |  | JavaScript가 들어 있는 프로젝트는 book-paper-library, context-lab, cue-route, dalbit-lake, healing-forest-trip, honey-voice-log, json-viewer, mockup-dessert, pack-flow, todo입니다. |
| C-09 | v1 | 1.00 | 1.00 | 1.00 |  |  | JavaScript가 들어 있는 프로젝트는 book-paper-library, context-lab, cue-route, dalbit-lake, healing-forest-trip, honey-voice-log, json-viewer, mockup-dessert, pack-flow, todo입니다. |
| C-10 | v0 | 0.00 | 0.00 | 0.00 |  | link | 그래프에 근거가 없어 답할 수 없습니다. |
| C-10 | v1 | 1.00 | 0.24 | 1.00 |  |  | React를 사용하지만 3D를 사용하지 않는 프로젝트는 cue-route, mockup-dessert, pack-flow, task-hive입니다. |
| C-11 | v0 | 0.00 | 0.00 | 0.00 |  | declined | 찾은 사실만으로는 답할 수 없습니다. 확인하지 못한 조건: 평가지표, 에이전트. |
| C-11 | v1 | 1.00 | 1.00 | 1.00 |  |  | 평가지표를 쓰지 않는 에이전트 프로젝트는 discord-newsletter와 news-pick입니다. |
| C-12 | v0 | 0.00 | 0.00 | 0.00 |  | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
| C-12 | v1 | 1.00 | 1.00 | 0.35 |  |  | 로그인은 여러 프로젝트에 걸쳐 구현되어 있으며, 각각의 파일 위치와 이유는 프로젝트별 문서에 적혀 있습니다. |
| C-13 | v1 | 1.00 | 1.00 | 1.00 |  |  | Qwen 모델을 쓰는 프로젝트는 book-paper-library, flux-pose-controller, llm-chatbot, pack-flow, task-hive입니다. |
| C-14 | v1 | 1.00 | 0.50 | 1.00 |  |  | gpt-6-luna 모델을 사용하는 프로젝트는 cs-router-agent와 cue-route입니다. |
| C-15 | v1 | 1.00 | 0.42 | 1.00 |  |  | 보안 문서가 있는 에이전트 프로젝트는 context-lab, cs-router-agent, cue-route, discord-newsletter, drama-newsletter입니다. |
| C-16 | v1 | 1.00 | 1.00 | 1.00 |  |  | PoC를 해 본 프로젝트는 cue-route, pack-flow, task-hive입니다. |
| C-17 | v1 | 1.00 | 0.75 | 1.00 |  |  | 목업은 있지만 PoC는 없는 프로젝트는 book-paper-library와 context-lab입니다. |
| S-01 | v0 |  |  |  | 1.00 | link | 그래프에 근거가 없어 답할 수 없습니다. |
| S-01 | v1 |  |  |  | 1.00 | retrieve | 그래프에 근거가 없어 답할 수 없습니다. |
