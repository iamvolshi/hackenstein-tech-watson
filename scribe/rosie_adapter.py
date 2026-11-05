"""ROSIE — the local execution half of the family, as Scribe uses it.

Two halves, vendored verbatim (see ``rosie/PROVENANCE.md`` and
``rosie-queue/PROVENANCE.md``):

1. **The queue** (``rosie-queue/`` — ArchePersona/rosie-queue): the
   command transport. The cloud issuer drops command JSON into
   ``commands/pending/``; the ROSIE poller on Darren's Windows box
   picks it up, runs it, and drops the result into
   ``commands/done/``. Pure JSON, no dependencies — this half always
   works, and Scribe's tests exercise it.
2. **The runtime** (``rosie/`` — CenturionOversight/ROSIE): the
   bounded local workspace — file tools, git inspection, shell
   execution — behind an approval policy (``ask`` / ``auto-write`` /
   ``yolo``). It needs ``pydantic`` (and, for the Strands/AWS path,
   ``strands-agents``, ``litellm``, ``google-adk``, AWS credentials,
   Python 3.14+). None of those is installed in this environment, so
   the runtime half is imported lazily: ``RosieRuntime.available``
   says whether it imported, and ``.unavailable_reason`` says why
   when it did not. The Strands/AWS path is never exercised in
   Scribe — the queue half is the Scribe seam; the runtime is
   present, bootable where its deps exist, and documented.

The adapter never calls a mutating tool without the policy the
caller set. Default policy is ``ask``: a write or shell call
prompts the user interactively. Scribe's own flows use the
read-only tools and the queue only.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_ROSIE_DIR = _ROOT / "rosie"
_DEFAULT_QUEUE = _ROOT / "rosie-queue" / "commands"


@dataclass(frozen=True)
class RosieCommand:
    """One queued command, as the transport defines it."""

    uuid: str
    cmd: str
    cwd: str | None = None
    timeout: int = 120

    def to_json(self) -> dict:
        return {"cmd": self.cmd, "cwd": self.cwd, "timeout": self.timeout}


class RosieQueue:
    """The rosie-queue protocol: pending/ -> done/, one JSON file per command.

    Works against any queue directory with the ``pending/`` + ``done/``
    layout — the vendored ``rosie-queue/commands/`` tree, or a scratch
    directory. Reading a result never deletes it; the poller owns that.
    """

    def __init__(self, queue_dir: Path | None = None) -> None:
        self.queue_dir = Path(queue_dir) if queue_dir is not None else _DEFAULT_QUEUE
        self.pending_dir = self.queue_dir / "pending"
        self.done_dir = self.queue_dir / "done"

    def issue(self, command: RosieCommand | str, *, cwd: str | None = None,
              timeout: int = 120) -> str:
        """Drop a command into pending/. Returns its UUID."""
        if isinstance(command, str):
            command = RosieCommand(uuid=str(uuid.uuid4()), cmd=command,
                                   cwd=cwd, timeout=timeout)
        self.pending_dir.mkdir(parents=True, exist_ok=True)
        path = self.pending_dir / f"{command.uuid}.json"
        path.write_text(json.dumps(command.to_json(), sort_keys=True),
                        encoding="utf-8")
        return command.uuid

    def read_result(self, command_uuid: str) -> dict | None:
        """The done/ file for a UUID, or None if the poller hasn't answered."""
        path = self.done_dir / f"{command_uuid}.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def poll(self, command_uuid: str, *, timeout: float = 30.0,
             interval: float = 0.5) -> dict | None:
        """Wait for a result, up to `timeout` seconds. None on timeout."""
        deadline = time.monotonic() + timeout
        while True:
            result = self.read_result(command_uuid)
            if result is not None:
                return result
            if time.monotonic() >= deadline:
                return None
            time.sleep(interval)

    def pending(self) -> list[str]:
        """UUIDs currently waiting in pending/ (excludes .gitkeep)."""
        if not self.pending_dir.is_dir():
            return []
        return sorted(p.stem for p in self.pending_dir.glob("*.json"))

    def done(self) -> list[str]:
        """UUIDs with a result in done/ (excludes .gitkeep)."""
        if not self.done_dir.is_dir():
            return []
        return sorted(p.stem for p in self.done_dir.glob("*.json"))


class RosieRuntime:
    """The ROSIE runtime's local tools, behind its approval policy.

    Imported lazily — constructing this object does not import the
    vendored runtime. Use `.available` first: in an environment
    without ROSIE's dependencies (pydantic at minimum), the runtime
    reports unavailable with the reason instead of raising at
    import time.
    """

    def __init__(self, workspace: Path | str, *, policy: str = "ask") -> None:
        self.workspace = Path(workspace)
        self.policy_name = policy
        self._tools = None
        self._error: Exception | None = None
        try:
            import sys
            if str(_ROSIE_DIR) not in sys.path:
                sys.path.insert(0, str(_ROSIE_DIR))
            import wrapper.policy as rosie_policy
            import wrapper.runtime as rosie_runtime
            import wrapper.tools as rosie_tools
            mode = rosie_policy.ExecutionPolicy(policy)
            session = rosie_runtime.RuntimeSession(
                workspace=self.workspace,
                policy=rosie_policy.ApprovalPolicy(mode),
            )
            rosie_tools.set_default_session(session)
            rosie_tools.set_workspace_root(self.workspace)
            self._tools = rosie_tools
        except Exception as exc:  # noqa: BLE001 — reported, not hidden
            self._error = exc

    @property
    def available(self) -> bool:
        """True when the vendored runtime imported and a session exists."""
        return self._tools is not None

    @property
    def unavailable_reason(self) -> str:
        """Why the runtime is unavailable (empty string when available)."""
        return "" if self._error is None else f"{type(self._error).__name__}: {self._error}"

    def _require(self):
        if self._tools is None:
            raise RuntimeError(
                f"ROSIE runtime unavailable: {self.unavailable_reason}"
            )
        return self._tools

    # Read-only tools — safe under any policy.
    def list_directory(self, relative_path: str = ".", *,
                       recursive: bool = False) -> str:
        return self._require().list_directory(
            relative_path, recursive=recursive
        )

    def inspect_file(self, relative_path: str, *, start_line: int = 1,
                     line_count: int = 100) -> str:
        return self._require().inspect_file(
            relative_path, start_line=start_line, line_count=line_count
        )

    def inspect_git_status(self) -> str:
        return self._require().inspect_git_status()

    def search_workspace(self, query: str) -> str:
        return self._require().search_workspace(query)

    # Mutating tools — go through the approval policy the caller set.
    # Under the default `ask` policy these prompt the user; Scribe
    # never calls them unattended.
    def preview_write_file(self, relative_path: str, content: str) -> str:
        return self._require().preview_write_file(relative_path, content)

    def write_file(self, relative_path: str, content: str) -> str:
        return self._require().write_file(relative_path, content)

    def run_shell(self, command: str, *, timeout: int = 120) -> str:
        return self._require().run_shell(command, timeout=timeout)
