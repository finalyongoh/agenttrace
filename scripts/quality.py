"""Shared quality commands for editors, agents, Git hooks and CI."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIRS = ["src", "tests", "scripts", "integration_tests"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "check",
            "fix",
            "lint",
            "format-check",
            "typecheck",
            "test",
            "integration",
            "hooks",
        ],
        default="check",
        nargs="?",
    )
    action = parser.parse_args(argv).action
    commands = {
        "lint": [["ruff", "check", *PYTHON_DIRS]],
        "format-check": [["ruff", "format", "--check", *PYTHON_DIRS]],
        "typecheck": [["basedpyright"]],
        "test": [["pytest"]],
        "integration": [["pytest", "-o", "addopts=", "integration_tests"]],
        "fix": [["ruff", "check", "--fix", *PYTHON_DIRS], ["ruff", "format", *PYTHON_DIRS]],
        "hooks": [["pre_commit", "install"]],
    }
    steps = (
        [step for gate in ("lint", "format-check", "typecheck", "test") for step in commands[gate]]
        if action == "check"
        else commands[action]
    )
    for step in steps:
        command = [sys.executable, "-m", *step]
        env = os.environ.copy()
        if step[0] == "basedpyright":
            env["CI"] = "true"
        print("+", " ".join(command), flush=True)
        result = subprocess.run(command, cwd=ROOT, env=env, check=False)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
