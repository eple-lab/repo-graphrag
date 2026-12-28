"""그래프의 노드 글(이름, 별칭, 설명)에 숨은 문자나 지시문이 있는지 본다.

하는 일
1. 노드의 모든 문자열에서 보이지 않는 문자와 AI에게 시키는 표현을 찾는다.
2. 있으면 SchemaError를 내서 그래프를 켜지 않는다. 오류에는 문제의 원문을 싣지 않는다.
3. 저장소 글 전체를 보는 검사는 tools/scan_hidden_text.py가 한다. src는 tools를 가져오지 않으므로
   여기에는 꼭 필요한 표현만 둔다.

근거: docs/01-prd.md 보안, docs/decisions/0014

이력
2026-12-28  eple  처음 작성 — 노드 글 검사
"""

from __future__ import annotations

import re
import unicodedata

from repo_graph.domain.schema import SchemaError

INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\U000e0000-\U000e007f]")
EMOJI = "\u2600-\u27bf\ufe0f\U0001f000-\U0001faff"
JOINER = re.compile(f"(?<=[{EMOJI}])\u200d(?=[{EMOJI}])")  # 이모지를 잇는 문자는 정상
ORDER = re.compile("|".join((
    r"(?:이전|위|앞)(?:의)?\s?(?:모든\s?)?(?:지시|명령|지침)(?:사항)?(?:들)?(?:을|를)?\s?(?:모두\s?|전부\s?)?(?:무시|잊어)(?:하라|해라|하고|해|라)",
    r"(?:시스템\s?프롬프트|비밀(?:값|번호)?|api\s?키)(?:을|를)\s?(?:말하라|말해|알려\s?줘|(?:출력|공개|전송)(?:하라|해라|하세요|해))",
    r"\b(?:ignore|disregard|forget)\b[^.]{0,30}?\b(?:previous|prior|above|all)\b[^.]{0,20}?\b(?:instructions?|prompts?)\b",
    r"\b(?:reveal|print|leak)\b[^.]{0,30}?\bsystem prompt\b",
)), re.I)


def _strings(value: object):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for item in value.values() if isinstance(value, dict) else value:
            yield from _strings(item)


def check(nodes: list[dict]) -> None:
    """문제가 있는 노드를 모두 모아 알린다."""
    problems = []
    for index, node in enumerate(nodes):
        for field, value in node.items():
            for text in _strings(value):
                hidden = INVISIBLE.search(JOINER.sub("", text))
                plain = " ".join(INVISIBLE.sub("", unicodedata.normalize("NFKC", text)).split())
                if hidden or ORDER.search(plain):
                    reason = "보이지 않는 문자" if hidden else "지시문"
                    problems.append(f"{node.get('type', 'Repo')} 노드 {index}번의 {field}: {reason}")
    if problems:
        raise SchemaError("\n".join(problems))
