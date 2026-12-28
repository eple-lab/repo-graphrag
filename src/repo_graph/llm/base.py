"""LLM 연결이 지킬 약속과 오류. 에이전트는 이 파일만 알고 어느 회사 것인지 모른다.

근거: docs/decisions/0008-llm-providers.md

이력
2026-12-28  eple  처음 작성 — LLM 약속
"""

from __future__ import annotations

from typing import Protocol


class LLMError(Exception):
    """LLM 호출 실패. 문구에는 키, 주소, 원문 응답을 넣지 않는다."""

    message = "모델이 답하지 못했어요. 잠시 뒤 다시 해 주세요."


class LLMAuthError(LLMError):
    message = "API 키를 확인해 주세요. 키가 틀렸거나 이 모델을 쓸 수 없는 키예요."


class LLMBusyError(LLMError):
    message = "모델 사용 한도에 닿았거나 모델이 바빠요. 잠시 뒤 다시 해 주세요."


class LLMClient(Protocol):
    model: str

    def complete(self, system: str, user: str, schema: dict) -> tuple[dict, dict]:
        """(스키마에 맞는 JSON, 토큰 수)를 돌려준다. 실패하면 LLMError를 낸다."""
        ...
