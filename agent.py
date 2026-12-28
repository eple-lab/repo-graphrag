"""터미널에서 질문 하나를 실제 모델에 물어본다. 부르기 전에 예상 호출 수를 알린다.

하는 일
1. --yes가 없으면 모델을 부르지 않고 예상 호출 수만 알리고 끝난다.
2. 제공자, 모델, 키는 환경변수(LLM_PROVIDER 등)에서만 읽는다. 키를 명령에 적으면 기록에 남기 때문이다.
3. 실패하면 화면용 문구와 함께 응답 번호와 종류를 알린다.

근거: docs/04-cost-plan.md 호출 상한

이력
2026-12-28  eple  처음 작성
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from repo_graph.agent.flow import ask  # noqa: E402
from repo_graph.graph.store import load_graph  # noqa: E402
from repo_graph.llm.base import LLMError  # noqa: E402
from repo_graph.llm.factory import client_from_env  # noqa: E402


def describe(err: Exception) -> str:
    return f"{err.message} ({err})" if isinstance(err, LLMError) else str(err)


def main() -> int:
    parser = argparse.ArgumentParser(description="프로젝트 그래프에 질문한다.")
    parser.add_argument("question")
    parser.add_argument("--graph", choices=["v0", "v1"], default="v1")
    parser.add_argument("--yes", action="store_true", help="모델을 실제로 부른다")
    args = parser.parse_args()
    try:
        llm = client_from_env(os.environ)
    except (LLMError, ValueError) as err:
        print(describe(err), file=sys.stderr)
        return 1
    print(f"모델 {llm.model} · 최대 2번 호출", flush=True)
    if not args.yes:
        print("실제로 물어보려면 --yes를 붙이세요.")
        return 0
    try:
        graph = load_graph(Path("data/triples.json"), args.graph, detail=args.graph == "v1")
        state = ask(graph, llm, args.question)
    except (LLMError, ValueError) as err:
        print(describe(err), file=sys.stderr)
        return 1
    print(f"\n{state['answer']}\n")
    for fact in state["found"]["facts"]:
        print(f"- {fact['h']} -{fact['r']}-> {fact['t']}")
    print(f"\n호출 {state['calls']}번 · 입력 {state['tokens']['input']} · 출력 {state['tokens']['output']} · 멈춘 곳 {state['failure_stage']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
