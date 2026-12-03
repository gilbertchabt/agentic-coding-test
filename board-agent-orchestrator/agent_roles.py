from __future__ import annotations

from pathlib import Path

from agents import Agent

from tools import read_source_file, run_designated_test, write_source_file


ROOT = Path(__file__).resolve().parent


def _prompt(name: str) -> str:
    return (ROOT / "prompts" / name).read_text(encoding="utf-8")


def make_coder(project_rules: str, model: str) -> Agent:
    instructions = (
        _prompt("coder.md")
        + "\n\n"
        + project_rules
        + "\n\n"
        + "작업 규칙: 제공된 파일 도구만 사용하세요. "
        "읽기와 쓰기는 simple-board-dev/app.py 및 "
        "simple-board-dev/static/index.html에만 가능합니다. "
        "다른 경로, 셸, 테스트 도구를 사용하지 마세요."
    )
    return Agent(
        name="구현 에이전트",
        instructions=instructions,
        tools=[read_source_file, write_source_file],
        model=model,
    )


def make_tester(project_rules: str, model: str) -> Agent:
    instructions = (
        _prompt("tester.md")
        + "\n\n"
        + project_rules
        + "\n\n"
        + "작업 규칙: run_designated_test 도구만 사용하세요. "
        "도구는 고정된 tests/test_board.py만 실행합니다. "
        "파일 읽기·쓰기, 다른 도구, 셸 명령을 사용하지 마세요. "
        "테스트 도구가 돌려준 PASS/FAIL/BLOCKED를 그대로 근거로 보고하세요."
    )
    return Agent(
        name="테스트 에이전트",
        instructions=instructions,
        tools=[run_designated_test],
        model=model,
    )
