"""LLM 연결이 지킬 약속과 오류, 함께 쓰는 호출. 에이전트는 이 파일만 알고 어느 회사 것인지 모른다.

근거: docs/decisions/0008-llm-providers.md

이력
2026-12-28  eple  처음 작성 — LLM 약속
2026-12-28  eple  제공자가 함께 쓰는 호출과 오류 구분을 모으고, 응답 번호를 남김
"""

from __future__ import annotations

import re
from typing import Protocol

import httpx

KEY = re.compile(r"[A-Za-z0-9._\-]{20,200}")


class LLMError(Exception):
    """LLM 호출 실패. message는 화면용, 괄호 안 설명(detail)은 응답 번호와 종류만 담는다."""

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


def check_key(key: str) -> str:
    """키 모양이 틀리면 부르기 전에 LLMAuthError를 낸다."""
    if not KEY.fullmatch(key):
        raise LLMAuthError("키가 비었거나 모양이 다름")
    return key


def _kind(res: httpx.Response) -> str:
    """오류 종류를 나타내는 짧은 영문 이름만 꺼낸다. 긴 설명에는 계정 정보가 섞일 수 있어 버린다."""
    try:
        error = res.json()["error"]
        found = next((error[k] for k in ("status", "code", "type") if isinstance(error.get(k), str)), "")
    except (AttributeError, KeyError, TypeError, ValueError):
        found = ""
    return found if re.fullmatch(r"[A-Za-z_]{1,40}", found) else ""


def post(http: httpx.Client | None, url: str, headers: dict, body: dict) -> dict:
    """한 번 부르고 JSON 객체를 돌려준다. 실패는 종류에 맞는 LLMError로 바꾼다."""
    client = http or httpx.Client(timeout=30, follow_redirects=False)
    try:
        res = client.post(url, json=body, headers=headers)
    except httpx.HTTPError as err:
        raise LLMError(f"연결 실패 {type(err).__name__}") from None
    finally:
        if http is None:
            client.close()
    detail = f"{res.status_code} {_kind(res)}".strip()
    if res.status_code in (401, 403) or (res.status_code == 400 and "api key" in res.text.lower()):
        raise LLMAuthError(detail)
    if res.status_code in (429, 503):
        raise LLMBusyError(detail)
    if res.status_code != 200:
        raise LLMError(detail)
    try:
        data = res.json()
    except ValueError:
        raise LLMError("JSON이 아님") from None
    if not isinstance(data, dict):
        raise LLMError("응답 형식이 다름")
    return data
