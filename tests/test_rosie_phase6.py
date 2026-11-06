"""Phase 6 — Hands: ROSIE queue round-trip + approval policy.

The queue half is pure JSON and always runnable; the runtime half
needs pydantic, so in this environment it reports unavailable and
every call through the adapter refuses instead of executing — the
tests assert the refusal is honest, not that the runtime runs here.

The approval gate itself is proven at the layer that actually
exists here: the vendored ``rosie/wrapper/policy.py`` module is
pure stdlib, so it loads by file path even though the package
``__init__`` pulls in pydantic through ``tools``. The policy
module is the gate ``write_file`` / ``run_shell`` consult before
they touch anything.

The poller stand-in below mirrors the documented protocol of the
real Windows poller (``rosie-queue/README.md``): pick up
``pending/<uuid>.json``, execute it in the bounded workspace with
the timeout from the JSON, drop the result into
``done/<uuid>.json``. It is a stand-in, not the Windows poller:
it runs ``/bin/sh`` in a scratch workspace here, where the real
poller runs PowerShell on Darren's box. The transport — the JSON
shapes and the pending/ -> done/ handoff — is what is proven.
"""
import ast
import importlib.util
import io
import json
import subprocess
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from scribe.rosie_adapter import RosieQueue, RosieRuntime

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "rosie" / "wrapper" / "policy.py"
TOOLS_PATH = ROOT / "rosie" / "wrapper" / "tools.py"

RESULT_KEYS = {"exit", "stdout", "stderr", "finished_at", "cmd", "uuid"}
COMMAND_KEYS = {"cmd", "cwd", "timeout"}

# Fictional content only — nothing from any real command history.
ECHO_CMD = "echo alive"


def load_policy_module():
    """Load vendored policy.py by file path (stdlib-only; the package
    __init__ would pull pydantic in through tools)."""
    spec = importlib.util.spec_from_file_location(
        "rosie_policy_standalone", POLICY_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_poller_stand_in_once(queue_dir, workspace):
    """One poller pass: execute every pending command in the bounded
    scratch workspace and drop its result JSON into done/.

    Mirrors the real poller's protocol: pending/<uuid>.json in,
    done/<uuid>.json out, with the result shape
    {"exit","stdout","stderr","finished_at","cmd","uuid"}. The
    pending file is consumed once executed. Runs /bin/sh here;
    the real poller runs PowerShell on Darren's Windows box.
    """
    queue_dir = Path(queue_dir)
    pending_dir = queue_dir / "pending"
    done_dir = queue_dir / "done"
    done_dir.mkdir(parents=True, exist_ok=True)
    executed = []
    for pending_file in sorted(pending_dir.glob("*.json")):
        command = json.loads(pending_file.read_text(encoding="utf-8"))
        proc = subprocess.run(
            command["cmd"],
            shell=True,
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=command.get("timeout", 120),
        )
        result = {
            "exit": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "cmd": command["cmd"],
            "uuid": pending_file.stem,
        }
        (done_dir / f"{pending_file.stem}.json").write_text(
            json.dumps(result, sort_keys=True), encoding="utf-8"
        )
        pending_file.unlink()
        executed.append(pending_file.stem)
    return executed


# ------------------------------------------------------------------
# (a)–(c) Queue round-trip through the poller stand-in
# ------------------------------------------------------------------

def test_rosie_queue_round_trip_via_poller_stand_in(tmp_path):
    queue_dir = tmp_path / "queue"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    queue = RosieQueue(queue_dir)

    cmd_id = queue.issue(ECHO_CMD, cwd=str(workspace), timeout=30)

    # (a) pending file exists with the right JSON shape.
    pending_file = queue_dir / "pending" / f"{cmd_id}.json"
    assert pending_file.is_file()
    pending = json.loads(pending_file.read_text(encoding="utf-8"))
    assert set(pending) == COMMAND_KEYS
    assert pending["cmd"] == ECHO_CMD
    assert pending["cwd"] == str(workspace)
    assert pending["timeout"] == 30
    assert queue.read_result(cmd_id) is None

    # (b) poller stand-in executes it and drops a well-formed result.
    executed = run_poller_stand_in_once(queue_dir, workspace)
    assert executed == [cmd_id]
    assert queue.pending() == []
    done_file = queue_dir / "done" / f"{cmd_id}.json"
    assert done_file.is_file()
    done = json.loads(done_file.read_text(encoding="utf-8"))
    assert set(done) == RESULT_KEYS

    # (c) poll() returns it with matching uuid/cmd, exit code, stdout.
    result = queue.poll(cmd_id, timeout=5)
    assert result is not None
    assert result["uuid"] == cmd_id
    assert result["cmd"] == ECHO_CMD
    assert result["exit"] == 0
    assert result["stdout"].strip() == "alive"
    assert result["stderr"] == ""
    assert result["finished_at"]
    assert cmd_id in queue.done()


def test_rosie_queue_poll_times_out_when_no_result(tmp_path):
    queue = RosieQueue(tmp_path)
    cmd_id = queue.issue(ECHO_CMD)
    assert queue.poll(cmd_id, timeout=0.2, interval=0.05) is None
    assert cmd_id in queue.pending()


def test_rosie_queue_failing_command_reports_nonzero_exit(tmp_path):
    queue_dir = tmp_path / "queue"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    queue = RosieQueue(queue_dir)
    cmd_id = queue.issue("exit 3", cwd=str(workspace))
    run_poller_stand_in_once(queue_dir, workspace)
    result = queue.poll(cmd_id, timeout=5)
    assert result is not None
    assert result["exit"] == 3
    assert result["uuid"] == cmd_id


# ------------------------------------------------------------------
# (d) Approval gate under `ask` — at the policy layer that exists
# ------------------------------------------------------------------

def test_rosie_policy_ask_never_auto_approves():
    policy = load_policy_module()
    ask = policy.ApprovalPolicy(policy.ExecutionPolicy.ASK)
    assert ask.mode_name == "ask"
    assert ask.is_auto_approved("write") is False
    assert ask.is_auto_approved("shell") is False


def test_rosie_policy_ask_denies_on_no_and_on_eof():
    policy = load_policy_module()
    ask = policy.ApprovalPolicy(policy.ExecutionPolicy.ASK)
    with patch("builtins.input", return_value="n"):
        assert ask.request_approval("write", "write a file") is False
    assert ask.mode_name == "ask"  # denial changes nothing
    with patch("builtins.input", side_effect=EOFError):
        assert ask.request_approval("shell", "run a command") is False


def test_rosie_policy_ask_approves_on_yes_and_always_upgrades():
    policy = load_policy_module()
    ask = policy.ApprovalPolicy(policy.ExecutionPolicy.ASK)
    with patch("builtins.input", return_value="y"):
        assert ask.request_approval("write", "write a file") is True
    assert ask.mode_name == "ask"  # a yes does not change the mode
    with patch("builtins.input", return_value="a"):
        assert ask.request_approval("shell", "run a command") is True
    assert ask.mode_name == "yolo"  # "always" raises the mode


def test_rosie_policy_auto_write_and_yolo_matrix():
    policy = load_policy_module()
    auto = policy.ApprovalPolicy(policy.ExecutionPolicy.AUTO_WRITE)
    assert auto.is_auto_approved("write") is True
    assert auto.is_auto_approved("shell") is False
    yolo = policy.ApprovalPolicy(policy.ExecutionPolicy.YOLO)
    assert yolo.is_auto_approved("write") is True
    assert yolo.is_auto_approved("shell") is True
    # Auto-approved paths never prompt.
    with patch("builtins.input", side_effect=AssertionError("must not prompt")):
        assert auto.request_approval("write", "write a file") is True
        assert yolo.request_approval("shell", "run a command") is True


def test_rosie_policy_ask_prints_the_approval_prompt():
    policy = load_policy_module()
    ask = policy.ApprovalPolicy(policy.ExecutionPolicy.ASK)
    buf = io.StringIO()
    with patch("builtins.input", return_value="n"), redirect_stdout(buf):
        ask.request_approval("write", "write notes.txt")
    out = buf.getvalue()
    assert "[APPROVAL REQUIRED] write notes.txt" in out
    assert "[y]es" in out and "[N]o" in out


# ------------------------------------------------------------------
# Adapter level: default policy is ask; unavailable runtime refuses
# ------------------------------------------------------------------

def test_rosie_runtime_default_policy_is_ask(tmp_path):
    runtime = RosieRuntime(tmp_path)
    assert runtime.policy_name == "ask"


def test_rosie_runtime_unavailable_refuses_mutating_calls(tmp_path):
    """In this VM the runtime cannot import (no pydantic), so a
    mutating call through the adapter must raise — never silently
    execute, never silently succeed. Where pydantic exists the
    runtime is available instead (proven by the else branch)."""
    try:
        import pydantic  # noqa: F401
    except ImportError:
        pydantic_missing = True
    else:
        pydantic_missing = False
    runtime = RosieRuntime(tmp_path, policy="ask")
    if pydantic_missing:
        assert runtime.available is False
        assert "pydantic" in runtime.unavailable_reason
        with pytest.raises(RuntimeError, match="ROSIE runtime unavailable"):
            runtime.write_file("notes.txt", "hello")
        with pytest.raises(RuntimeError, match="ROSIE runtime unavailable"):
            runtime.run_shell("echo hello")
        # Read-only tools refuse the same way here — they cannot run
        # either, because tools.py itself needs pydantic to import.
        with pytest.raises(RuntimeError, match="ROSIE runtime unavailable"):
            runtime.list_directory(".")
        assert not (tmp_path / "notes.txt").exists()
    else:
        assert runtime.available is True


# ------------------------------------------------------------------
# (e) Read-only tools run freely under any policy — by construction
# ------------------------------------------------------------------

READ_ONLY_TOOLS = (
    "list_directory",
    "search_workspace",
    "inspect_file",
    "preview_write_file",
    "inspect_git_status",
    "inspect_git_diff",
    "inspect_git_log",
)
MUTATING_TOOLS = (
    "write_file",
    "apply_patch",
    "run_shell",
    "move_path",
    "delete_path",
)


def _tools_with_approval_call():
    tree = ast.parse(TOOLS_PATH.read_text(encoding="utf-8"))
    gated = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for child in ast.walk(node):
                if (
                    isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                    and child.func.attr == "request_approval"
                ):
                    gated.add(node.name)
    return gated


def test_rosie_read_only_tools_never_consult_the_policy():
    """Measured on the vendored source: none of the read-only tools
    calls request_approval, so under any policy — ask included —
    they run without a prompt. Every mutating tool does consult it."""
    gated = _tools_with_approval_call()
    for name in READ_ONLY_TOOLS:
        assert name not in gated, f"{name} consults the approval policy"
    for name in MUTATING_TOOLS:
        assert name in gated, f"{name} does not consult the approval policy"


# ------------------------------------------------------------------
# (f) The two halves stay separate modules
# ------------------------------------------------------------------

def test_rosie_queue_works_while_runtime_is_unavailable(tmp_path):
    """The queue half needs no pydantic, no runtime, no policy:
    it works even when the runtime half reports unavailable."""
    runtime = RosieRuntime(tmp_path, policy="ask")
    queue = RosieQueue(tmp_path / "queue")
    cmd_id = queue.issue(ECHO_CMD)
    assert cmd_id in queue.pending()
    # The queue result does not depend on the runtime at all.
    result = queue.poll(cmd_id, timeout=0.1, interval=0.05)
    assert result is None  # no poller ran; nothing invented


def test_rosie_vendored_trees_unmodified():
    """No edits under rosie/ or rosie-queue/ — the adapter is the
    only Scribe-side code; vendored code is never edited."""
    out = subprocess.run(
        ["git", "status", "--porcelain", "--", "rosie", "rosie-queue"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert out.strip() == "", f"vendored tree modified:\n{out}"
