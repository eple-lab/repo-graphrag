"""LLM이 고른 조회 계획의 모양. 여기 없는 것은 LLM이 요청해도 하지 않는다.

하는 일
1. 목적(goal)마다 쓰는 칸을 정하고, 길이와 개수를 제한한다.
2. LLM에 줄 JSON 스키마를 만든다. 관계 이름은 지금 그래프에 있는 것만 고르게 한다.

근거: docs/02-architecture.md 에이전트 흐름

이력
2026-12-28  eple  처음 작성 — 조회 계획
2026-12-28  eple  경량 에이전트 속성 추가
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Text = Field(max_length=80)
FLAGS = ("uses_agent", "light_agent", "uses_3d", "main_language")


class Condition(BaseModel):
    """프로젝트를 고르는 조건. value가 없으면 '아무 값이나 하나라도'라는 뜻이다."""

    model_config = ConfigDict(extra="forbid")
    relation: str = Text
    value: str | None = Field(default=None, max_length=80)
    exclude: bool = False


class Flag(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: Literal["uses_agent", "light_agent", "uses_3d", "main_language"]
    value: str = Text
    exclude: bool = False


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: Literal["repos", "values", "connect", "feature", "unknown"]
    repos: list[str] = Field(default=[], max_length=4)
    relations: list[str] = Field(default=[], max_length=4)
    conditions: list[Condition] = Field(default=[], max_length=4)
    flags: list[Flag] = Field(default=[], max_length=3)
    shared: bool = False
    feature: str | None = Field(default=None, max_length=80)
    unsupported: list[str] = Field(default=[], max_length=4)


def plan_schema(relations: list[str], has_flags: bool, has_features: bool) -> dict:
    """그래프에 있는 것만 고를 수 있는 JSON 스키마."""
    text = {"type": "string"}
    maybe = {"type": ["string", "null"]}
    goals = ["repos", "values", "connect", *(["feature"] if has_features else []), "unknown"]
    relation = {"type": "string", "enum": relations}

    def items(properties: dict) -> dict:
        return {"type": "array", "items": {"type": "object", "properties": properties, "required": list(properties)}}

    fields = {
        "goal": {"type": "string", "enum": goals},
        "repos": {"type": "array", "items": text},
        "relations": {"type": "array", "items": relation},
        "conditions": items({"relation": relation, "value": maybe, "exclude": {"type": "boolean"}}),
        "shared": {"type": "boolean"},
        "unsupported": {"type": "array", "items": text},
    }
    if has_flags:
        fields["flags"] = items({"field": {"type": "string", "enum": list(FLAGS)}, "value": text, "exclude": {"type": "boolean"}})
    if has_features:
        fields["feature"] = maybe
    return {"type": "object", "properties": fields, "required": list(fields)}
