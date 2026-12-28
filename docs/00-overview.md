# 개요

> 나는 저장소 그래프로 **eple의 작업을 처음 보는 사람**이 **어떤 기술과 구조로 무엇을 만들었는지, 프로젝트가 서로 어떻게 이어지는지 근거와 함께 찾도록** 돕는다. 이를 위해 그래프에 **아키텍처·도메인·서비스 같은 노드와 구현 사례 층, Agent·3D 속성**을 더한다.

## 문제
저장소 목록에는 이름, 설명, 언어만 보입니다. 다음은 저장소를 하나씩 열어야 알 수 있습니다.
- 에이전트 프로젝트들은 어떤 기술을 함께 쓰나
- 3D를 쓰는 웹 프로젝트는 무엇인가
- 분야가 다른 두 프로젝트를 잇는 프로젝트가 있나
- 이 기능은 어느 프로젝트의 어떤 파일에서 만들었고, 왜 그렇게 했나

## 대표 시나리오
"뉴스레터 에이전트와 3D 숲 산책 앱을 잇는 프로젝트가 있어?"라고 물으면, 에이전트가 `discord-newsletter → LangGraph → cue-route → React → healing-forest-trip` 경로를 찾아 답하고, 조회한 삼중항과 부분 그래프를 옆에 보여 줍니다.

## 범위
| | 내용 |
| --- | --- |
| 대상 | `eple-lab` 계정의 **공개** 저장소만 ([D-0002](decisions/0002-public-repos-only.md)) |
| 처음 | 관련 있는 저장소 3개와 대조 저장소 1개 ([D-0001](decisions/0001-start-small.md)) |
| 다음 | 내용이 있는 공개 저장소 23개 전체 |

## 시작 저장소
| 저장소 | 고른 이유 |
| --- | --- |
| [discord-newsletter](https://github.com/eple-lab/discord-newsletter) | Python 에이전트 |
| [cue-route](https://github.com/eple-lab/cue-route) | 에이전트이면서 웹 화면이 있어 두 분야를 잇는다 |
| [healing-forest-trip](https://github.com/eple-lab/healing-forest-trip) | 3D 멀티플레이어 웹 |
| [json-viewer](https://github.com/eple-lab/json-viewer) | 대조용. 외부 라이브러리가 없어, 이어지지 않는 것을 이어졌다고 답하는지 본다 |

## 성공 기준
[목표 체크리스트](06-goals.md)의 완료 기준 3가지를 모두 채우는 것입니다. 만드는 순서는 [프로젝트 계획](09-plan.md)에 있습니다.
