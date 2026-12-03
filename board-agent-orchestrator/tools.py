"""Restricted Agents SDK tools for the board-agent-orchestrator agents.

The coder can read/write only the two allowlisted simple-board-dev files.
The tester receives only a tool to run one fixed test file.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

from agents import function_tool


WORK_ROOT = Path(__file__).resolve().parent
BOARD_ROOT = WORK_ROOT.parent / "simple-board-dev"
ALLOWED_SOURCE_FILES = {
    "simple-board-dev/app.py": BOARD_ROOT / "app.py",
    "simple-board-dev/static/index.html": BOARD_ROOT / "static" / "index.html",
}
TEST_FILE = WORK_ROOT / "tests" / "test_board.py"
TEST_TIMEOUT_SECONDS = 60


def _allowed_source_path(relative_path: str) -> Path:
    """Resolve one of the two explicitly allowed simple-board-dev files."""
    normalized = relative_path.replace("\\", "/")
    if normalized not in ALLOWED_SOURCE_FILES:
        raise ValueError(
            "허용된 파일은 simple-board-dev/app.py와 "
            "simple-board-dev/static/index.html뿐입니다."
        )

    board_root = BOARD_ROOT.resolve()
    canonical_path = board_root.joinpath(*normalized.split("/", 1)[1].split("/"))
    path = canonical_path.resolve()
    if path != canonical_path:
        raise ValueError("허용 파일 경로에 심볼릭 링크가 있어 접근을 거부했습니다.")
    try:
        path.relative_to(board_root)
    except ValueError as exc:
        raise ValueError("simple-board-dev 작업 폴더 밖의 파일에는 접근할 수 없습니다.") from exc
    return path


@function_tool
def read_source_file(relative_path: str) -> str:
    """Read only simple-board-dev/app.py or its static/index.html."""
    path = _allowed_source_path(relative_path)
    if not path.is_file():
        raise FileNotFoundError(f"파일이 없습니다: {relative_path}")
    return path.read_text(encoding="utf-8")


@function_tool
def write_source_file(relative_path: str, content: str) -> str:
    """Write only simple-board-dev/app.py or its static/index.html."""
    path = _allowed_source_path(relative_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    return f"저장 완료: {relative_path}"


def _redact(text: str | bytes | None, secret: str | None) -> str:
    if text is None:
        return ""
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    if secret:
        return text.replace(secret, "[API KEY REDACTED]")
    return text


@function_tool
def run_designated_test() -> str:
    """Run only board-agent-orchestrator/tests/test_board.py with Python."""
    test_path = TEST_FILE.resolve()
    try:
        test_path.relative_to(WORK_ROOT)
    except ValueError as exc:
        raise ValueError("테스트 파일이 작업 루트 밖에 있습니다.") from exc
    if not test_path.is_file():
        return "BLOCKED: 지정 테스트 파일 tests/test_board.py가 없습니다."

    api_key = os.environ.get("OPENAI_API_KEY")
    child_env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() != "OPENAI_API_KEY"
    }
    try:
        result = subprocess.run(
            [sys.executable, str(test_path)],
            cwd=WORK_ROOT,
            env=child_env,
            shell=False,
            capture_output=True,
            text=True,
            timeout=TEST_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = _redact(exc.stdout, api_key)
        stderr = _redact(exc.stderr, api_key)
        return (
            f"BLOCKED: 테스트가 {TEST_TIMEOUT_SECONDS}초 안에 끝나지 않았습니다.\n"
            f"stdout:\n{stdout}\nstderr:\n{stderr}"
        )

    status = "PASS" if result.returncode == 0 else "FAIL"
    stdout = _redact(result.stdout, api_key)
    stderr = _redact(result.stderr, api_key)
    return (
        f"{status} (exit={result.returncode})\n"
        f"stdout:\n{stdout}\nstderr:\n{stderr}"
    )
