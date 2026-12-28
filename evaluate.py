"""확인 문항을 전후 그래프에 돌려 지표를 잰다. 부르기 전에 예상 호출 수를 알린다.

하는 일
1. --yes가 없으면 모델을 부르지 않는다. --report는 저장한 결과로 표만 다시 만든다.
2. 끊기면 같은 명령으로 이어서 한다.

근거: docs/08-evaluation.md, docs/04-cost-plan.md 호출 상한

이력
2026-12-28  eple  처음 작성
2026-12-29  eple  새 문항 5건에 맞춰 호출 상한을 62번으로
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from repo_graph.evaluation.runner import BudgetError, PacedLLM, report, run  # noqa: E402
from repo_graph.llm.base import LLMError  # noqa: E402
from repo_graph.llm.factory import client_from_env  # noqa: E402

DATA, OUT = Path("data"), Path("output/evaluation")


def main() -> int:
    parser = argparse.ArgumentParser(description="확인 문항으로 전후 그래프를 평가한다.")
    parser.add_argument("--yes", action="store_true", help="모델을 실제로 부른다")
    parser.add_argument("--report", action="store_true", help="저장한 결과로 표만 다시 만든다")
    parser.add_argument("--budget", type=int, default=62, help="이번 실행의 최대 호출 수(한도 오류도 센다)")
    args = parser.parse_args()
    if args.report:
        print(report(json.loads((OUT / "results.json").read_text("utf-8")), DATA, OUT))
        return 0
    try:
        llm = PacedLLM(client_from_env(os.environ), args.budget)
    except (LLMError, ValueError) as err:
        print(f"{getattr(err, 'message', '')} {err}".strip(), file=sys.stderr)
        return 1
    print(f"모델 {llm.model} · 이번 실행 최대 {args.budget}번 호출", flush=True)
    if not args.yes:
        print("실제로 돌리려면 --yes를 붙이세요.")
        return 0
    try:
        saved = run(llm, DATA, OUT, lambda line: print(line, flush=True))
    except (BudgetError, LLMError) as err:
        reason = "정한 호출 수를 다 썼습니다" if isinstance(err, BudgetError) else f"{err.message} ({err})"
        print(f"멈췄습니다: {reason}. 호출 {llm.used}번. 같은 명령으로 이어서 할 수 있습니다.", file=sys.stderr)
        return 1
    print(f"\n호출 {llm.used}번(한도 오류 {llm.busy}번 포함)\n")
    print(report(saved, DATA, OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
