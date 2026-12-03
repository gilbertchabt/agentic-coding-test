from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path
import re
import sys

from agents import RunConfig, Runner

from agent_roles import make_coder, make_tester


ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = ROOT.parent
BOARD_ROOT = REPOSITORY_ROOT / "simple-board-dev"
PROMPTS_ROOT = ROOT / "prompts"
MAX_ATTEMPTS = 3
MAX_AGENT_TURNS = 20
MODEL = os.environ.get("OPENAI_MODEL", "gpt-6-luna")


def read_required_file(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"필요한 파일이 없습니다: {path}")
    return path.read_text(encoding="utf-8")


def load_task(task_argument: str | None) -> tuple[Path, str]:
    task_path = Path(task_argument) if task_argument else Path("prompts/add-author-search.md")
    if not task_path.is_absolute():
        task_path = ROOT / task_path
    task_path = task_path.resolve()
    try:
        task_path.relative_to(PROMPTS_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("작업 요청 파일은 prompts 폴더 안에 있어야 합니다.") from exc
    return task_path, read_required_file(task_path)


def load_project_rules() -> str:
    guide = read_required_file(BOARD_ROOT / "AGENTS.md")
    skill = read_required_file(
        BOARD_ROOT / ".agents" / "skills" / "local-board-dev" / "SKILL.md"
    )
    return f"\n\n--- simple-board-dev/AGENTS.md ---\n{guide}\n\n--- 게시판 Skill ---\n{skill}"


def result_status(run_result) -> tuple[str | None, str | None]:
    """Return the status and output produced by the tester's fixed test tool."""
    for item in run_result.new_items:
        if getattr(item, "type", None) != "tool_call_output_item":
            continue
        output = str(getattr(item, "output", ""))
        match = re.match(r"\s*(PASS|FAIL|BLOCKED)\b", output)
        if match:
            return match.group(1), output
    return None, None


def safe_text(value: object) -> str:
    text = str(value)
    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key:
        text = text.replace(api_key, "[API KEY REDACTED]")
    return text


async def run_agent(agent, prompt: str):
    return await Runner.run(
        agent,
        prompt,
        max_turns=MAX_AGENT_TURNS,
        run_config=RunConfig(tracing_disabled=True),
    )


async def orchestrate(task_path: Path, task_text: str) -> int:
    if not os.environ.get("OPENAI_API_KEY"):
        print("오류: OPENAI_API_KEY 환경 변수가 설정되어 있지 않습니다.")
        return 2

    project_rules = load_project_rules()
    coder = make_coder(project_rules, MODEL)
    tester = make_tester(project_rules, MODEL)
    feedback = ""

    print(f"작업: {task_path.relative_to(ROOT)}")
    print(f"모델: {MODEL}")
    print(f"최대 시도 횟수: {MAX_ATTEMPTS}")

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n[{attempt}/{MAX_ATTEMPTS}] 구현 에이전트 실행")
        coder_prompt = (
            f"요청 파일: {task_path.relative_to(ROOT)}\n\n"
            f"요청 내용:\n{task_text}\n\n"
            f"프로젝트 지침:\n{project_rules}\n\n"
            "허용된 파일 도구로 필요한 파일을 먼저 읽고, 허용된 파일만 수정하세요. "
            "수정이 끝나면 변경 사항을 짧게 보고하고 멈추세요."
        )
        if feedback:
            coder_prompt += f"\n\n이전 테스트의 실패 보고:\n{feedback}"

        try:
            coder_result = await run_agent(coder, coder_prompt)
        except Exception as exc:
            print(f"구현 에이전트 오류: {type(exc).__name__}")
            return 1
        print("구현 에이전트가 작업을 마쳤습니다.")
        if coder_result.final_output:
            print(safe_text(coder_result.final_output))

        print(f"[{attempt}/{MAX_ATTEMPTS}] 테스트 에이전트 실행")
        tester_prompt = (
            f"원래 요청:\n{task_text}\n\n"
            f"프로젝트 지침:\n{project_rules}\n\n"
            "지금 지정 테스트 도구를 정확히 한 번 실행하세요. 도구 결과를 근거로 "
            "PASS, FAIL, BLOCKED 중 하나와 실패 근거를 보고하세요. "
            "테스트 파일이나 게시판 소스는 수정하지 마세요."
        )
        try:
            tester_result = await run_agent(tester, tester_prompt)
        except Exception as exc:
            print(f"테스트 에이전트 오류: {type(exc).__name__}")
            return 1

        status, test_output = result_status(tester_result)
        if status is None:
            print("테스트 결과: BLOCKED (지정 테스트 도구가 실행되지 않았습니다.)")
            if tester_result.final_output:
                print(safe_text(tester_result.final_output))
            return 1

        print(f"테스트 결과: {status}")
        if test_output:
            print(safe_text(test_output))
        if tester_result.final_output:
            print(safe_text(tester_result.final_output))

        if status == "PASS":
            print(f"성공: {attempt}회차에 완료")
            return 0
        if status == "BLOCKED":
            print("테스트 환경을 준비한 뒤 다시 실행해 주세요.")
            return 1

        feedback = (
            f"테스트 도구 결과:\n{test_output}\n\n"
            f"테스트 에이전트 보고:\n{tester_result.final_output}"
        )

    print("실패: 최대 시도 횟수 3회에 도달했습니다.")
    return 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="구현 에이전트와 테스트 에이전트를 순서대로 실행합니다."
    )
    parser.add_argument(
        "--task",
        help="prompts 폴더 안의 작업 요청 파일 (기본값: prompts/add-author-search.md)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        task_path, task_text = load_task(args.task)
        return asyncio.run(orchestrate(task_path, task_text))
    except (FileNotFoundError, ValueError) as exc:
        print(f"오류: {exc}")
        return 2
    except KeyboardInterrupt:
        print("사용자가 실행을 중단했습니다.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
