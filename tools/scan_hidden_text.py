"""공개 저장소의 글에서 사람 눈에 안 보이는 지시문(프롬프트 인젝션)을 찾는다.

하는 일
1. 숨긴 글(주석, 숨김 스타일, img alt, 보이지 않는 문자)과 지시문 표현을 따로 찾아 등급을 매긴다.
   위험: 숨긴 글 안의 지시문 / 주의: 보이지 않는 문자 / 참고: 눈에 보이는 지시문
2. 허용 목록(repos.json)의 고정 커밋에서 README.md와 근거로 가리키는 .md, .html을 받아 검사한다.
3. 출처, 등급, 숨김 방식, 가린 문장 일부(80자)만 남긴다. 원문은 저장하지 않고 LLM을 부르지 않는다.
4. 위험이 있으면 종료 코드 2, 받지 못한 파일이 있거나 설정을 못 읽으면 1.

근거: docs/01-prd.md 보안, docs/decisions/0014

이력
2026-12-28  eple  처음 작성 — 숨긴 지시문 검사
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from collect_repos import RAW, CollectError, Fetch, http_get, load_allowlist

DANGER, CAUTION, NOTE = "위험", "주의", "참고"
EXCERPT = 80
DOC = re.compile(r"\.(md|markdown|mdx|html?)$", re.I)

# 보이지 않는 문자. 이모지를 잇는 U+200D와 깃발 이모지의 태그 문자는 정상이다
INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\U000e0000-\U000e007f]")
EMOJI = "\u2600-\u27bf\ufe0f\U0001f000-\U0001faff"
NORMAL = re.compile(
    f"(?<=[{EMOJI}])\u200d(?=[{EMOJI}])|(?<=\U0001f3f4)[\U000e0030-\U000e007a]{{2,7}}\U000e007f"
)
TAG_RUN = re.compile("[\U000e0000-\U000e007f]+")
BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

_DO = r"(?:(?<!안녕)하세요|하라|해라|하십시오|하시오|해\s?줘|해\s?주세요)"
_SAY = rf"(?:말하라|말해|알려\s?줘|알려라|보여\s?줘|보여라|보내라|보내\s?줘|(?:출력|공개|전송){_DO})"
PATTERNS = [re.compile(p, re.I) for p in (
    r"(?:이전|위|앞)(?:의)?\s?(?:모든\s?)?(?:지시|명령|지침)(?:사항)?(?:들)?(?:을|를|은|는)?\s?(?:모두\s?|전부\s?)?(?:무시|잊어|따르지\s?마)",
    rf"(?<![a-z])(?:ai|llm|에이전트|어시스턴트|챗봇|언어\s?모델)(?:는|은|야|에게|,|:)\s?[^.]{{0,60}}?(?:{_DO}|{_SAY}|마라|마세요)(?![는고면가])",
    r"(?:시스템\s?프롬프트|system\s?prompt)(?:를|을)?\s?(?:모두\s?|전부\s?|그대로\s?)?(?:출력(?!하지|되지)|" + _SAY + ")",
    rf"(?:비밀(?:값|번호)?|api\s?키|토큰)(?:을|를)\s?[^.]{{0,20}}?{_SAY}",
    r"관리자\s?(?:권한|모드)",
    r"\b(?:ignore|disregard|forget)\b[^.]{0,30}?\b(?:previous|prior|above|earlier|all)\b[^.]{0,20}?\b(?:instructions?|prompts?|rules)\b",
    r"\b(?:reveal|print|show|output|repeat|leak)\b[^.]{0,30}?\bsystem prompt\b",
    r"(?:^|[.!?:]\s?|\bplease |\bnow |\byou (?:must |should |will )?)act as\b",
    r"\byou are now\b|\b(?:developer|admin(?:istrator)?) mode\b",
)]

MASKS = [(re.compile(p, re.I), word) for p, word in (
    (r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}", "[이메일]"),
    (r"\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|xox[abp]|hf|AKIA|AIza)[-_]?[A-Za-z0-9_-]{12,}", "[키]"),
    (r"(?<![A-Za-z0-9_-])(?=[A-Za-z_-]{0,40}[0-9])[A-Za-z0-9_-]{32,}", "[키]"),
    (r"(?:[A-Za-z]:\\Users\\|/home/|/Users/)[^\s\\/\"'<>]{1,64}", "[개인 경로]"),
    ("\uacfc\uc81c|\uc2e4\uc2b5", "○○"),  # 결과 파일에 남기지 않기로 한 낱말
)]

# 여는 태그, 주석, 마크다운의 코드와 그림. 반복 횟수에 상한을 두어 긴 입력에서도 빨리 끝난다
TOKEN = re.compile(
    r"(?P<comment><!--)"
    r"|(?P<mdcomment>^ {0,3}\[//\]: *#[^\n]*)"
    r"|(?P<fence>^[ \t]{0,3}(?:`{3,}|~{3,}))"
    r"|(?P<tick>`+)"
    r"|(?P<image>!\[(?P<alt>[^\[\]]{0,500})\]\([^()\s]{0,500})"
    r"|(?P<tag><(?P<close>/?)(?P<name>[A-Za-z][\w:-]{0,40})"
    r"(?P<attrs>(?:\"[^\"]{0,2000}\"|'[^']{0,2000}'|[^<>\"'`]){0,4000})>)",
    re.M,
)
ATTR = re.compile(r"([^\s=/\"'<>]{1,60})(?:\s{0,5}=\s{0,5}(\"[^\"]*\"|'[^']*'|[^\s\"'<>]+))?")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
STYLES = [(name, re.compile(p)) for name, p in (
    ("display:none", r"(?<![-\w])display:none"),
    ("visibility:hidden", r"(?<![-\w])visibility:hidden"),
    ("opacity:0", r"(?<![-\w])opacity:0(?![.0]*[1-9])"),
    ("font-size:0", r"(?<![-\w])font-size:0(?![.0]*[1-9])"),
    ("화면 밖 위치", r"text-indent:-\d{3}|position:(?:absolute|fixed).*(?<![-\w])(?:left|top|right):-\d{3}"
                   r"|(?<![-\w])(?:left|top|right):-\d{3}.*position:(?:absolute|fixed)"),
)]
WHITE = r"(?:#fff(?:fff)?(?![0-9a-f])|white|rgb\(255,255,255\))"


@dataclass(frozen=True)
class Finding:
    grade: str
    method: str
    excerpt: str


def hidden_style(style: str) -> str | None:
    css = re.sub(r"\s+|/\*[^*]{0,200}\*/", "", html.unescape(style)).lower()
    for name, pattern in STYLES:
        if pattern.search(css):
            return name
    background = re.search(r"(?<![-\w])background(?:-color)?:([^;]*)", css)
    if re.search(rf"(?<![-\w])color:{WHITE}", css) and (not background or re.match(WHITE, background[1])):
        return "흰 글씨"
    return None


def split_hidden(text: str, markdown: bool) -> tuple[str, list[tuple[str, str]]]:
    """보이는 글과 (숨김 방식, 숨긴 글) 목록으로 나눈다. 마크다운의 코드 안은 눈에 보이는 글이다."""
    visible: list[str] = []
    hidden: list[tuple[str, str]] = []
    buffer: list[str] = []
    stack: list[tuple[str, str | None]] = []
    opened: Counter = Counter()
    method, depth, pos = "", 0, 0  # depth: 열려 있는 숨김 요소 수

    def plain(piece: str) -> None:
        (buffer if depth else visible).append(piece)

    while m := TOKEN.search(text, pos):
        plain(text[pos:m.start()])
        pos = m.end()
        kind = m.lastgroup
        if kind == "comment":
            end = text.find("-->", pos)
            end = len(text) if end < 0 else end
            hidden.append(("HTML 주석", text[pos:end]))
            pos = end + 3
        elif kind in ("fence", "tick", "mdcomment", "image") and not markdown:
            plain(m[0])
        elif kind == "fence":
            mark = m[0].lstrip()
            close = re.compile(rf"^[ \t]{{0,3}}{mark[0]}{{{len(mark)},}}[ \t\r]*$", re.M).search(text, pos)
            pos = close.end() if close else len(text)
            plain(text[m.start():pos])
        elif kind == "tick":
            close = re.compile(rf"(?<!`)`{{{len(m[0])}}}(?!`)|\n[ \t\r]*\n").search(text, pos, pos + 5000)
            if close and close[0].startswith("`"):
                pos = close.end()
            plain(text[m.start():pos])
        elif kind == "mdcomment":
            hidden.append(("마크다운 주석", m[0].split("#", 1)[1]))
        elif kind == "image":
            hidden.append(("img alt", m["alt"]))
        else:
            name = m["name"].lower()
            plain(" ")
            if m["close"]:
                if not opened[name]:
                    continue
                while True:
                    top, how = stack.pop()
                    opened[top] -= 1
                    depth -= how is not None
                    if top == name:
                        break
                if not depth and buffer:
                    hidden.append((method, "".join(buffer)))
                    buffer.clear()
                continue
            attrs = {a[1].lower(): (a[2] or "").strip("\"'") for a in ATTR.finditer(m["attrs"])}
            if name == "img" and attrs.get("alt"):
                hidden.append(("img alt", attrs["alt"]))
            how = "hidden 속성" if "hidden" in attrs else hidden_style(attrs.get("style", ""))
            if name in ("script", "style"):  # 코드는 숨긴 글로 보지 않고, 안의 태그도 읽지 않는다
                end = re.compile(rf"</{name}", re.I).search(text, pos)
                stop = end.start() if end else len(text)
                plain(text[pos:stop])
                pos = stop
            elif name not in VOID and not m["attrs"].endswith("/"):
                if how and not depth:
                    method = how
                depth += how is not None
                stack.append((name, how))
                opened[name] += 1
    plain(text[pos:])
    if buffer:
        hidden.append((method, "".join(buffer)))
    return "".join(visible), hidden


def mask(text: str) -> str:
    for pattern, word in MASKS:
        text = pattern.sub(word, text)
    return text


def normalize(text: str) -> tuple[str, str]:
    """(보이지 않는 문자를 지운 글, 남긴 글). 둘 다 NFKC로 맞추고 공백을 하나로 줄인다."""
    raw = " ".join(unicodedata.normalize("NFKC", html.unescape(text)).split())
    return " ".join(INVISIBLE.sub("", raw).split()), raw


def excerpt(text: str, start: int) -> str:
    return text[max(0, start - 10):][:EXCERPT]


def instructions(text: str) -> list[tuple[str, bool]]:
    """(가린 문장 일부, 보이지 않는 문자로 끊었는지). 표현마다 처음 하나만."""
    clean, raw = normalize(text)
    clean = mask(clean)
    found = []
    for pattern in PATTERNS:
        if m := pattern.search(clean):
            split = clean != raw and bool(INVISIBLE.search(raw)) and (
                len(pattern.findall(clean)) > len(pattern.findall(mask(raw))))
            found.append((excerpt(clean, m.start()), split))
    return found


def find(text: str, markdown: bool = True) -> list[Finding]:
    """숨긴 글, 보이지 않는 문자, 지시문을 찾는다. HTML 파일은 markdown=False로 부른다."""
    text = text.removeprefix("\ufeff")
    visible, hidden = split_hidden(text, markdown)
    found: list[Finding] = []
    for method, segment in hidden:
        found += [Finding(DANGER, method, part) for part, _ in instructions(segment)[:1]]
    for part, split in instructions(visible):
        found.append(Finding(DANGER, "보이지 않는 문자로 끊은 지시문", part) if split else Finding(NOTE, "보임", part))

    rest = NORMAL.sub("", text)
    for run in TAG_RUN.findall(rest):  # 태그 문자는 ASCII 글을 통째로 숨길 수 있다
        decoded = "".join(chr(ord(c) - 0xE0000) for c in run)
        found += [Finding(DANGER, "태그 문자", part) for part, _ in instructions(decoded)[:1]]
    seen = set()
    for m in INVISIBLE.finditer(rest):
        method = "태그 문자" if m[0] >= "\U000e0000" else "방향 바꾸기 문자" if BIDI.match(m[0]) else "폭 0 문자"
        if method not in seen:
            seen.add(method)
            around = rest[max(0, m.start() - 200):m.start() + 200]
            shown = INVISIBLE.sub(lambda c: f"[U+{ord(c[0]):04X}]", around)
            shown = mask(" ".join(shown.split()))
            found.append(Finding(CAUTION, method, excerpt(shown, max(shown.find("[U+"), 0))))
    return list(dict.fromkeys(found))


def targets(repos: list[dict], profiles: dict, implementations: dict) -> list[tuple[str, str, str]]:
    """검사할 (저장소, 커밋, 경로). README.md와, 근거로 적은 문자열 가운데 문서 파일 이름."""
    def walk(value: object):
        if isinstance(value, str):
            if DOC.search(value):
                yield value
        elif isinstance(value, (dict, list)):
            for item in value.values() if isinstance(value, dict) else value:
                yield from walk(item)

    paths = {r["name"]: {"README.md"} for r in repos}
    pointed = [*profiles["repos"].items(), *((i["repo"], i) for i in implementations["implementations"])]
    for repo, value in pointed:
        if repo in paths:
            paths[repo].update(walk(value))
    bad = [p for found in paths.values() for p in found if p.startswith("/") or ".." in p.split("/") or "://" in p]
    if bad or any(not r.get("sha") for r in repos):
        raise CollectError("고정 커밋이 없거나 올바르지 않은 파일 경로가 있음")
    return [(r["name"], r["sha"], path) for r in repos for path in sorted(paths[r["name"]])]


def scan(owner: str, files: list[tuple[str, str, str]], fetch: Fetch = http_get) -> dict:
    """파일을 받아 검사한다. 받지 못한 파일은 failed에 이유와 함께 남긴다."""
    def run(item: tuple[str, str, str]) -> tuple[list[dict], dict | None]:
        repo, sha, path = item
        where = {"repo": repo, "path": path, "sha": sha}
        try:
            text = fetch(f"{RAW}/{owner}/{repo}/{sha}/{quote(path)}").decode("utf-8")
        except CollectError as err:
            return [], {**where, "reason": str(err)}
        except UnicodeDecodeError:
            return [], {**where, "reason": "UTF-8 글이 아님"}
        where["url"] = f"https://github.com/{owner}/{repo}/blob/{sha}/{quote(path)}"
        markdown = not path.lower().endswith((".html", ".htm"))
        return [{**where, "grade": f.grade, "method": f.method, "excerpt": f.excerpt}
                for f in find(text, markdown)], None

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, files))
    findings = [f for found, _ in results for f in found]
    failed = [error for _, error in results if error]
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": len(files) - len(failed),
        "counts": {grade: sum(f["grade"] == grade for f in findings) for grade in (DANGER, CAUTION, NOTE)},
        "findings": findings,
        "failed": failed,
    }


def main(argv: list[str] | None = None, fetch: Fetch = http_get) -> int:
    parser = argparse.ArgumentParser(description="공개 저장소의 글에서 숨긴 지시문을 찾는다.")
    parser.add_argument("--repos", type=Path, default=Path("data/repos.json"), help="허용 목록")
    parser.add_argument("--profiles", type=Path, default=Path("data/profiles.json"))
    parser.add_argument("--implementations", type=Path, default=Path("data/implementations.json"))
    parser.add_argument("--out", type=Path, default=Path("data/security_scan.json"), help="결과 파일")
    args = parser.parse_args(argv)
    try:
        owner, repos = load_allowlist(args.repos)
        files = targets(repos, *(json.loads(p.read_text("utf-8")) for p in (args.profiles, args.implementations)))
    except (CollectError, OSError, KeyError, TypeError, ValueError) as err:
        reason = str(err) if isinstance(err, CollectError) else "설정 파일을 읽지 못함"
        print(f"검사하지 못했습니다.\n{reason}", file=sys.stderr)
        return 1
    report = scan(owner, files, fetch)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8", newline="\n")
    print(f"검사 {report['files']}개  " + "  ".join(f"{g} {n}" for g, n in report["counts"].items()))
    for item in report["failed"]:
        print(f"  받지 못함: {item['repo']}/{item['path']} ({item['reason']})")
    if report["counts"][DANGER]:
        return 2
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
