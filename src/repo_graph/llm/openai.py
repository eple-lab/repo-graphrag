"""OpenAI Responses API 연결.

하는 일
1. 한 번 부르고 JSON을 받는다. 실패해도 저절로 다시 부르지 않는다(최소 사용).
2. 생각 단계를 끄고(effort none), store를 꺼서 질문과 답이 남지 않게 한다.
3. 엄격한 스키마에 필요한 additionalProperties: false를 모든 객체에 붙인다.

근거: docs/decisions/0008-llm-providers.md · https://developers.openai.com/api/docs/guides/structured-outputs

이력
2026-12-28  eple  처음 작성 — OpenAI 연결
"""

from __future__ import annotations

import json

import httpx

from repo_graph.llm.base import LLMError, check_key, post

URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-6-luna"


def strict(schema):
    """객체마다 '적지 않은 칸은 받지 않음'을 붙인 새 스키마를 만든다."""
    if isinstance(schema, list):
        return [strict(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    made = {k: strict(v) for k, v in schema.items()}
    return made | {"additionalProperties": False} if schema.get("type") == "object" else made


class OpenAIClient:
    def __init__(self, key: str, model: str = DEFAULT_MODEL, http: httpx.Client | None = None) -> None:
        self._key = check_key(key)
        self.model = model
        self._http = http

    def __repr__(self) -> str:
        return f"OpenAIClient(model={self.model!r})"

    def complete(self, system: str, user: str, schema: dict) -> tuple[dict, dict]:
        data = post(self._http, URL, {"Authorization": f"Bearer {self._key}"}, {
            "model": self.model,
            "input": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "store": False,
            "max_output_tokens": 2048,
            "reasoning": {"effort": "none"},
            "text": {"format": {"type": "json_schema", "name": "reply", "strict": True, "schema": strict(schema)}},
        })
        try:
            text = "".join(part["text"] for item in data["output"] if item["type"] == "message"
                           for part in item["content"] if part["type"] == "output_text")
            answer = json.loads(text)
        except (KeyError, TypeError, ValueError):
            raise LLMError("응답 형식이 다름") from None
        if data.get("status") != "completed" or not isinstance(answer, dict):
            raise LLMError("끝까지 답하지 않음")
        usage = data.get("usage") or {}
        return answer, {"input": usage.get("input_tokens", 0), "output": usage.get("output_tokens", 0)}
