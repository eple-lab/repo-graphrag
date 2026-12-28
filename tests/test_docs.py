"""보고서에 옮겨 적은 지시문이 코드와 같은지 확인한다. 한쪽만 고치면 떨어진다.

이력
2026-12-29  eple  처음 작성
"""

from pathlib import Path

from repo_graph.agent.prompts import ANSWER, GUARD, PLAN


def test_report_shows_the_prompts_in_use():
    report = (Path(__file__).parents[1] / "REPORT.md").read_text("utf-8").splitlines()
    missing = [line for line in (GUARD + PLAN + ANSWER).splitlines() if line not in report]
    assert missing == []
