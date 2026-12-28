"""제공자 이름으로 LLM 연결을 만든다. 제공자를 더할 때는 이 파일의 표에 한 줄을 넣는다.

하는 일
1. 연결된 제공자와, 자리만 있고 아직 연결하지 않은 제공자를 구분해 알린다.
2. 다른 제공자로 저절로 넘어가지 않는다. 어느 모델이 답했는지 헷갈리지 않기 위해서다.

근거: docs/decisions/0008-llm-providers.md

이력
2026-12-28  eple  처음 작성 — Gemini와 OpenAI 고르기
"""

from __future__ import annotations

from collections.abc import Mapping

from repo_graph.llm.base import LLMClient
from repo_graph.llm.gemini import GeminiClient
from repo_graph.llm.openai import OpenAIClient

PROVIDERS = {"gemini": (GeminiClient, "GEMINI_API_KEY"), "openai": (OpenAIClient, "OPENAI_API_KEY")}
PLANNED = ("anthropic", "opencode")


def make_client(provider: str, key: str, model: str | None = None) -> LLMClient:
    """연결을 만든다. 모르는 제공자는 ValueError, 키 모양이 틀리면 LLMAuthError를 낸다."""
    if provider in PLANNED:
        raise ValueError(f"{provider}는 아직 연결하지 않았습니다. 지금은 {', '.join(PROVIDERS)}만 쓸 수 있습니다.")
    if provider not in PROVIDERS:
        raise ValueError(f"LLM 제공자는 {', '.join(PROVIDERS)} 가운데 하나여야 합니다.")
    kind, _ = PROVIDERS[provider]
    return kind(key, model) if model else kind(key)


def client_from_env(env: Mapping[str, str]) -> LLMClient:
    """LLM_PROVIDER, LLM_MODEL과 그 제공자의 키로 연결을 만든다."""
    provider = env.get("LLM_PROVIDER", "").strip() or "gemini"
    name = PROVIDERS[provider][1] if provider in PROVIDERS else ""
    return make_client(provider, env.get(name, "").strip(), env.get("LLM_MODEL", "").strip() or None)
