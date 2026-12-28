#!/usr/bin/env bash
# 비밀값 · 개인정보 검사 — 로컬 pre-commit 훅과 GitHub Actions가 같은 이 스크립트를 부른다.
# 프로젝트에서는 .githooks/check-secrets.sh 로 둔다(.githooks/ 는 검사에서 빠져, 이 파일의 패턴 글자가 스스로를 막지 않는다).
#
# 하는 일
# 1. 검사 대상 diff에서 "추가된 줄"만 꺼낸다. (.githooks/ 폴더는 뺀다)
#    --staged          : 커밋될 내용 (git diff --cached)   <- .githooks/pre-commit
#    --range A...B     : PR의 base...head 차이             <- .github/workflows/secret-check.yml
# 2. 아래 패턴(정규식 원본은 이 파일 한곳뿐 — 문서에 예시를 적지 않는다)에 걸리는 줄을 찾는다.
#    공개 저장소일 때만 "모든 드라이브의 절대 경로"도 막는다(아래 '공개 여부').
# 3. .githooks/allow-patterns 의 예외(줄 전체가 "줄번호:내용" 모양에 맞으면 뺌)에 걸리는 줄은 뺀다.
# 4. 남은 줄이 있으면 "파일:줄번호: 내용"을 (걸린 값은 가려서) 보여 주고 종료 코드 1. 없으면 0.
#    git diff 자체가 실패하면(잘못된 범위 등) 통과시키지 않고 종료 코드 2.
#
# 공개 여부
# - .githooks/settings 의 PUBLIC_REPO=yes|no (저장소에 커밋). 파일이 없거나 값이 비면 공개로 본다(안전한 쪽).
# - 환경변수 REPO_PUBLIC=yes|no 가 있으면 그것이 이긴다(Actions가 GitHub의 실제 공개 여부로 넣는다).
#   둘이 다르면 경고 한 줄을 띄운다(settings 파일을 고치라고).
#
# 한계: 실명 · GitHub 아이디는 패턴으로 못 잡는다(눈으로 확인).
#
# 근거: 가이드 templates/git-hooks/README.md · pack-flow scripts/check-secrets.sh (2026-11-20, 로컬 훅과 CI가 같은 스크립트)
#
# 이력
# 2026-12-14  dalbit  처음 작성 — pack-flow의 check-secrets.sh를 틀로 옮김. 기존 틀(pre-commit)의 예외 형식과
#                     sk- 길이 기준을 유지하고, 공개/비공개에 따라 드라이브 경로 검사를 켜고 끔
# 2026-12-29  eple    환경변수 검사를 켜고, 값의 첫 글자만 가려지던 것을 끝까지 가리게 고침

# CRLF로 저장돼도 돌게(맥·리눅스 bash에는 이 옵션이 없어 조용히 넘어간다). 주석 끝 \r은 무시된다.
(set -o igncr) 2>/dev/null && set -o igncr # CRLF 대비
set -u

# 모든 경우에 쓰는 패턴 (패턴 글자 자체가 걸리지 않게 / 를 [/]로 쓴다)
PATTERNS=(
  # 이메일 주소
  '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}'
  # 사용자 폴더 경로 (윈도우 · 맥 · 리눅스)
  '[A-Za-z]:[\/]+[Uu]sers[\/]+[^\/ ]+'
  '[/]Users[/][A-Za-z0-9._-]+[/]'
  '[/]home[/][A-Za-z0-9._-]+[/]'
  # file 주소 (콜론 뒤 슬래시 셋)
  'file:[/][/][/][^][:space:]"'"'"'<>|]*'
  # GitHub · OpenAI · Slack · AWS 토큰 (sk- 는 task-처럼 낱말 속에 든 것은 건너뜀)
  '(ghp_|gho_|ghu_|ghs_|github_pat_)[A-Za-z0-9_]{8,}'
  '(^|[^A-Za-z0-9_])sk-[A-Za-z0-9_-]{8,}'
  'xox[abpr]-[A-Za-z0-9-]{8,}'
  'AKIA[0-9A-Z]{16}'
  # JWT (Supabase 옛 anon · service_role 키 형식)
  'eyJ[A-Za-z0-9_-]{10,}[.][A-Za-z0-9_-]{10,}'
  # Supabase 새 키 (secret · publishable 접두어)
  'sb_(secret|publishable)_[A-Za-z0-9_-]{10,}'
  # Google · Gemini API 키
  'AIza[0-9A-Za-z_-]{30,}'
  # 비밀 환경변수에 값이 붙은 줄 (값이 빈 줄 .env.example 은 통과). 끝까지 맞춰야 화면에서 값 전체가 가려진다
  '(GEMINI_API_KEY|OPENAI_API_KEY|OPENCODE_API_KEY|GITHUB_TOKEN)[[:space:]]*[=:][[:space:]]*["'"'"']?[^[:space:]"'"'"'#][^[:space:]"'"'"']*'
)

# 공개 저장소일 때만 더하는 패턴: 모든 드라이브의 절대 경로 (낱말 속 "p://" 같은 것은 앞 글자 검사로 뺀다)
PUBLIC_PATTERNS=(
  # (뒤쪽 [^...]* 는 가림 표시가 경로 끝까지 덮도록 — 폴더·사용자 이름이 화면에 남지 않게)
  '(^|[^A-Za-z0-9_])[A-Za-z]:[\/]+[A-Za-z0-9._$-][^][:space:]"'"'"'<>|]*'
)

SEP="$(printf '\001')"

# ---- 인자 ------------------------------------------------------------------
mode="${1:---staged}"
root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "[비밀값 검사] git 저장소 안에서 실행하세요." >&2; exit 2; }
cd "$root" || exit 2

base_cmd=(git -c core.quotepath=false diff -U0 --no-color --no-ext-diff --src-prefix=a/ --dst-prefix=b/)
case "$mode" in
  --staged) diff_cmd=("${base_cmd[@]}" --cached -- . ':(exclude).githooks') ;;
  --range)
    case "${2:-}" in
      ""|-*) echo "사용법: $0 --range <base>...<head>" >&2; exit 2 ;;
    esac
    diff_cmd=("${base_cmd[@]}" "$2" -- . ':(exclude).githooks') ;;
  *) echo "사용법: $0 [--staged | --range <base>...<head>]" >&2; exit 2 ;;
esac

# ---- 공개 여부 ---------------------------------------------------------------
settings_file="$root/.githooks/settings"
from_file=""
if [ -f "$settings_file" ]; then
  from_file="$(tr -d '\r' < "$settings_file" | sed -n 's/^[[:space:]]*PUBLIC_REPO[[:space:]]*=[[:space:]]*\([A-Za-z]*\).*$/\1/p' | head -n 1 | tr 'A-Z' 'a-z')"
fi
case "$from_file" in yes|no) ;; *) from_file="yes" ;; esac   # 없거나 이상하면 공개로 본다

is_public="$from_file"
env_val="$(printf '%s' "${REPO_PUBLIC:-}" | tr -d '\r' | tr 'A-Z' 'a-z')"
case "$env_val" in
  yes|no)
    is_public="$env_val"
    if [ "$env_val" != "$from_file" ]; then
      echo "[비밀값 검사] 경고: REPO_PUBLIC=$env_val 인데 .githooks/settings 는 PUBLIC_REPO=$from_file 로 읽힙니다. settings 파일을 고치세요." >&2
    fi ;;
esac

all_patterns=("${PATTERNS[@]}")
[ "$is_public" = "yes" ] && all_patterns+=("${PUBLIC_PATTERNS[@]}")
joined="$(IFS='|'; echo "${all_patterns[*]}")"

# ---- diff ------------------------------------------------------------------
# diff를 먼저 받아 두고, git이 실패하면(잘못된 범위 등) 통과시키지 않고 멈춘다 — 검사 실패를 '깨끗함'으로 보지 않는다.
if ! diff_out="$("${diff_cmd[@]}")"; then
  echo "[비밀값 검사] git diff 실행에 실패해 검사하지 못했습니다: ${diff_cmd[*]}" >&2
  exit 2
fi

# 추가된 줄을 "파일<SEP>줄번호<SEP>내용"으로 만든다. (머리 +++ b/<파일>, 쪽 머리 @@ -a,b +c,d @@ 로 줄번호 계산)
added="$(printf '%s\n' "$diff_out" | awk -v S="$SEP" '
  /^diff --git / { hdr = 1; next }
  hdr && /^\+\+\+ / { f = substr($0, 7); next }
  /^@@ /     { hdr = 0; split($3, a, ","); n = substr(a[1], 2) + 0; next }
  !hdr && /^\+/ { print f S n S substr($0, 2); n++ }
')"

[ -z "$added" ] && exit 0

# 줄 번호(1부터)가 적힌 목록으로 입력에서 줄을 고른다. pick yes|no 목록 : yes=목록에 있는 줄, no=없는 줄
pick() {
  local want="$1" list="$2"
  awk -v want="$want" 'NR == FNR { w[$1] = 1; next } ((FNR in w) == (want == "yes"))' <(printf '%s\n' "$list") -
}

# 1) 패턴 검사 — 내용 부분만 본다(파일 이름은 보지 않음)
contents="$(printf '%s\n' "$added" | sed -E "s/^[^$SEP]*$SEP[0-9]+$SEP//")"
idx="$(printf '%s\n' "$contents" | grep -anE -- "$joined" | cut -d: -f1)"
[ -z "$idx" ] && exit 0
hits="$(printf '%s\n' "$added" | pick yes "$idx")"

# 2) 예외 — 줄 전체를 "줄번호:내용" 모양으로 보고 예외 패턴에 맞으면 뺀다
allow_file="$root/.githooks/allow-patterns"
if [ -n "$hits" ] && [ -f "$allow_file" ]; then
  rules="$(tr -d '\r' < "$allow_file" | grep -vE '^[[:space:]]*(#|$)' || true)"
  if [ -n "$rules" ]; then
    rule_joined="$(printf '%s\n' "$rules" | paste -sd '|' -)"
    keyed="$(printf '%s\n' "$hits" | sed -E "s/^[^$SEP]*$SEP([0-9]+)$SEP/\1:/")"
    drop="$(printf '%s\n' "$keyed" | grep -anE -- "$rule_joined" | cut -d: -f1)"
    if [ -n "$drop" ]; then
      hits="$(printf '%s\n' "$hits" | pick no "$drop")"
    fi
  fi
fi

# 3) 보고
if [ -n "$hits" ]; then
  echo "[비밀값 검사] 아래 줄에서 키 · 이메일 · 개인 경로로 보이는 값을 찾아 멈췄습니다."
  # 걸린 값은 가려서 보여 준다 — Actions 로그는 공개 저장소에서 누구나 볼 수 있다.
  printf '%s\n' "$hits" \
    | sed -E "s/^([^$SEP]*)$SEP([0-9]+)$SEP/\1:\2: /" \
    | sed -E "s${SEP}(${joined})${SEP}‹가림›${SEP}g" \
    | cut -c1-200
  echo
  echo "- 진짜 비밀값이면: 지우고 다시 git add 후 커밋. 이미 push했다면 키를 즉시 재발급."
  echo "- 경로면: 저장소 안 상대 경로나 os.tmpdir(), 환경변수로."
  echo "- 비밀값이 아니면: --no-verify로 넘기지 말고 .githooks/allow-patterns 에 예외를 적으세요(줄번호:내용 전체에 맞는 패턴)."
  exit 1
fi
exit 0
