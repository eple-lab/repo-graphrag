"""Gemini Interactions API 연결.

하는 일
1. 한 번 부르고 JSON을 받는다. 실패해도 저절로 다시 부르지 않는다(최소 사용).
2. store를 꺼서 질문과 답이 Google 쪽 대화 기록으로 남지 않게 한다.
3. 키는 머리글로만 보내고, 오류에는 종류만 담는다.

근거: docs/decisions/0008-llm-providers.md · https://ai.google.dev/gemini-api/docs/structured-output

이력
2026-12-28  eple  처음 작성 — Gemini 연결
2026-12-28  eple  호출과 오류 구분을 base.py로 옮김
"""

from __future__ import annotations

import json

import httpx

from repo_graph.llm.base import LLMError, check_key, post

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


class GeminiClient:
    def __init__(self, key: str, model: str = DEFAULT_MODEL, http: httpx.Client | None = None) -> None:
        self._key = check_key(key)
        self.model = model
        self._http = http

    def __repr__(self) -> str:
        return f"GeminiClient(model={self.model!r})"

    def complete(self, system: str, user: str, schema: dict) -> tuple[dict, dict]:
        data = post(self._http, URL, {"x-goog-api-key": self._key, "Api-Revision": "2026-05-20"}, {
            "model": self.model,
            "system_instruction": system,
            "input": user,
            "store": False,
            "generation_config": {"max_output_tokens": 2048},
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        })
        try:
            text = "".join(part["text"] for step in data["steps"] if step["type"] == "model_output"
                           for part in step["content"] if part["type"] == "text")
            answer = json.loads(text)
        except (KeyError, TypeError, ValueError):
            raise LLMError("응답 형식이 다름") from None
        if data.get("status") != "completed" or not isinstance(answer, dict):
            raise LLMError("끝까지 답하지 않음")
        usage = data.get("usage") or {}
        return answer, {"input": usage.get("total_input_tokens", 0),
                        "output": usage.get("total_output_tokens", 0) + usage.get("total_thought_tokens", 0)}
