"""Gemini Interactions API 연결.

하는 일
1. 한 번 부르고 JSON을 받는다. 실패해도 저절로 다시 부르지 않는다(최소 사용).
2. store를 꺼서 질문과 답이 Google 쪽 대화 기록으로 남지 않게 한다.
3. 키는 머리글로만 보내고, 오류에는 종류만 담는다.

근거: docs/decisions/0008-llm-providers.md · https://ai.google.dev/gemini-api/docs/structured-output

이력
2026-12-28  eple  처음 작성 — Gemini 연결
"""

from __future__ import annotations

import json
import re

import httpx

from repo_graph.llm.base import LLMAuthError, LLMBusyError, LLMError

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
KEY = re.compile(r"[A-Za-z0-9._\-]{20,200}")


class GeminiClient:
    def __init__(self, key: str, model: str = DEFAULT_MODEL, http: httpx.Client | None = None) -> None:
        if not KEY.fullmatch(key):
            raise LLMAuthError
        self.model = model
        self._key = key
        self._http = http or httpx.Client(timeout=30, follow_redirects=False)

    def __repr__(self) -> str:
        return f"GeminiClient(model={self.model!r})"

    def complete(self, system: str, user: str, schema: dict) -> tuple[dict, dict]:
        body = {
            "model": self.model,
            "system_instruction": system,
            "input": user,
            "store": False,
            "generation_config": {"max_output_tokens": 2048},
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        }
        try:
            res = self._http.post(URL, json=body, headers={"x-goog-api-key": self._key, "Api-Revision": "2026-05-20"})
        except httpx.HTTPError:
            raise LLMError from None
        if res.status_code in (401, 403) or (res.status_code == 400 and "api key" in res.text.lower()):
            raise LLMAuthError
        if res.status_code in (429, 503):
            raise LLMBusyError
        try:
            res.raise_for_status()
            data = res.json()
            text = "".join(part["text"] for step in data["steps"] if step["type"] == "model_output"
                           for part in step["content"] if part["type"] == "text")
            answer = json.loads(text)
        except (httpx.HTTPStatusError, KeyError, TypeError, ValueError):
            raise LLMError from None
        if data.get("status") != "completed" or not isinstance(answer, dict):
            raise LLMError
        usage = data.get("usage") or {}
        return answer, {"input": usage.get("total_input_tokens", 0),
                        "output": usage.get("total_output_tokens", 0) + usage.get("total_thought_tokens", 0)}
