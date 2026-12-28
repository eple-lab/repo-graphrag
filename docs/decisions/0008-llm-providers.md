# D-0008 LLM은 Gemini, Claude, OpenCode를 API 키로 바꿔 쓰고 최소로 부른다

- 날짜: 2026-12-28 / 상태: 확정 (eple)

## 배경
에이전트는 질문에서 관계를 고를 때와 답을 쓸 때 LLM이 필요하다. 그래프를 만들 때는 쓰지 않는다([D-0005](0005-code-first-extraction.md)).

## 선택지
| 안 | 좋은 점 | 나쁜 점 |
| --- | --- | --- |
| A. 하나만 고정 | 단순하다 | 한도나 요금이 바뀌면 코드를 고쳐야 한다 |
| **B. 셋을 설정으로 바꾸기** | 키가 있는 것을 골라 쓴다 | 연결 코드와 테스트가 늘어난다 |

## 결정
B. eple: "opencode, claude, gemini API 키 사용하도록 설정(최소 사용)".

기본은 Gemini다. eple: "Gemini로 만들자". Claude와 OpenCode는 아직 연결하지 않았다.

Claude 제안: 모델은 `gemini-3.5-flash-lite`로 하고, 한 번의 평가에는 한 모델만 쓴다.

## 확인한 것 (2026-12-28, 공식 문서)
- Gemini API에는 무료 등급이 있지만 모든 모델이 해당하지는 않는다. 확인한 무료 등급 모델 가운데 유료 단가가 가장 낮은 것은 `gemini-3.5-flash-lite`다(100만 토큰에 입력 $0.30, 출력 $2.50). 무료 등급으로 보낸 내용은 Google이 제품 개선에 쓸 수 있다. ([가격](https://ai.google.dev/gemini-api/docs/pricing))
- Gemini는 기본으로 대화를 보관하므로 `store: false`로 끈다.
- OpenCode는 콘솔에서 만든 API 키로 직접 부를 수 있다. 다만 **무료 채팅 모델은 OpenCode 앱에서만** 쓸 수 있어, 이 프로젝트에서는 충전한 잔액이 필요하다.

- 브라우저에서 바로 부르기: Gemini와 Claude는 GitHub Pages 주소에서의 호출을 허용했다. OpenCode는 확인한 주소(`/inference/openai/v1/responses`)에서 허용하지 않았다. 키 없이 사전 요청만 보내 확인했다.

## 결과
- `LLM_PROVIDER`와 `LLM_MODEL`로 고른다. 키는 `.env`에만 둔다.
- 질문마다 최대 2번 부른다. 근거가 없으면 1번에서 멈추고, 실패해도 저절로 다시 부르지 않는다.
- 준비된 질문의 답은 저장해 다시 부르지 않는다.
- 테스트는 가짜 LLM으로 한다. 평가는 기본 1번만 돌린다(최대 48번 호출).
