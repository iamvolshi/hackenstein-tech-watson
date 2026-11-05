"""Deterministic tool-worker subprocess execution.

Centralizes the worker subprocess mechanics shared by the tool-worker
adapters: subprocess execution, stdout/stderr capture, exception conversion
and terminal exit-code selection.
"""

from __future__ import annotations

import subprocess
import sys
from typing import TextIO

WORKER_FAILURE_PREFIX = "PEEP worker execution failed: "


def run_tool_command(
    arguments: list[str],
    input_text: str | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run a tool subprocess and return its canonical exit code.

    Ordinary launch/execution failures that raise before a subprocess return
    code is obtained are converted into exit code 1 with one deterministic
    stderr diagnostic.  KeyboardInterrupt and SystemExit propagate unchanged.

    When ``input_text`` is not None the subprocess receives exactly that
    text through stdin, after which stdin closes (child observes EOF).
    """
    if stdout is None:
        stdout = sys.stdout
    if stderr is None:
        stderr = sys.stderr
    try:
        completed = subprocess.run(
            arguments,
            input=input_text,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
    except Exception as exc:
        stderr.write(WORKER_FAILURE_PREFIX + str(exc) + "\n")
        stderr.flush()
        return 1
    if completed.stdout:
        stdout.write(completed.stdout)
    if completed.stderr:
        stderr.write(completed.stderr)
    stdout.flush()
    stderr.flush()
    return completed.returncode