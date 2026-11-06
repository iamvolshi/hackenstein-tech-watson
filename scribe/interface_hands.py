"""ROSIE hands for the interface — fenced, approval default ask.

Plain words: the interface's hands live here so
``scribe/interface.py`` stays under its line cap. One
mixin, one job: ROSIE's work environment, approval records,
and the queue handoff.

The rules, from Darren's ruling 6: single user, fenced in.
ROSIE works out of one folder she is given, and only that
folder — never the whole computer, never outside it. She runs
PowerShell, and approval is default ask: nothing moves without
a visible approval step, and nothing runs inline here. The
queue is the only way a hand moves; the real poller runs
PowerShell on Darren's Windows box.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from .peep_adapter import utcnow_iso
from .rosie_adapter import RosieCommand


class InterfaceHands:
    """ROSIE hand methods for ``ScribeInterface`` (mixin).

    Uses ``self.data_dir``, ``self._environment`` and
    ``self.queue``, all set up by ``ScribeInterface.__init__``.
    """

    # -- ROSIE hands: fenced, approval default ask --------------------

    def set_environment(self, workspace_dir: str | Path) -> dict:
        """Define ROSIE's work environment: one folder, and only it.

        The path must exist and be a directory. Stored in a single
        file, rewritten only by this setup call. Policy is always
        "ask", shell is PowerShell — that is the point of the hands.
        """
        path = Path(workspace_dir)
        if not path.is_dir():
            raise ValueError(
                f"ROSIE workspace must be an existing directory: {workspace_dir!r}"
            )
        env = {"workspace": str(path), "policy": "ask", "shell": "powershell"}
        (self.data_dir / "rosie-environment.json").write_text(
            json.dumps(env, sort_keys=True), encoding="utf-8"
        )
        self._environment = dict(env)
        return dict(env)

    def _approvals_path(self) -> Path:
        return self.data_dir / "rosie-approvals.jsonl"

    def _read_approvals(self) -> dict[str, dict]:
        """Current approval record per uuid (latest line wins)."""
        current: dict[str, dict] = {}
        path = self._approvals_path()
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                current[row["uuid"]] = row
        return current

    def request_hand(self, cmd: str, cwd: str | Path | None = None,
                     timeout: int = 120) -> dict:
        """Ask for a hand to move — nothing moves yet.

        Refuses unless an environment is set and the working
        directory (default: the workspace) sits inside it — never
        the whole computer, never outside. Creates an approval
        record and returns it WITHOUT issuing anything.
        """
        if self._environment is None:
            raise ValueError(
                "no ROSIE environment set — set one first with set_environment"
            )
        if not isinstance(cmd, str) or not cmd.strip():
            raise ValueError("a hand needs a command")
        if not isinstance(timeout, int) or timeout <= 0:
            raise ValueError("timeout must be a whole number of seconds above 0")
        workspace = Path(self._environment["workspace"]).resolve()
        target = Path(cwd).resolve() if cwd is not None else workspace
        if target != workspace and workspace not in target.parents:
            raise ValueError(
                f"refusing: {target} is outside the ROSIE workspace {workspace}"
            )
        record = {
            "uuid": uuid.uuid4().hex,
            "cmd": cmd,
            "cwd": str(target),
            "timeout": timeout,
            "status": "awaiting_approval",
        }
        with self._approvals_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        return dict(record)

    def approve_hand(self, approval_uuid: str) -> dict:
        """Approve a waiting hand: it goes into the queue, and only there.

        Only from "awaiting_approval". Nothing runs inline, nothing
        runs here at all — the queue transport is the seam, and the
        real poller runs PowerShell on Darren's Windows box.
        """
        record = self._read_approvals().get(approval_uuid)
        if record is None:
            raise ValueError(f"unknown ROSIE approval: {approval_uuid!r}")
        if record.get("status") != "awaiting_approval":
            raise ValueError(
                f"ROSIE approval {approval_uuid!r} is {record.get('status')}, "
                "not awaiting approval"
            )
        self.queue.issue(
            RosieCommand(uuid=approval_uuid, cmd=record["cmd"],
                         cwd=record["cwd"], timeout=record["timeout"])
        )
        with self._approvals_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(
                {"uuid": approval_uuid, "status": "approved_issued",
                 "when": utcnow_iso()}, sort_keys=True) + "\n")
        return {"uuid": approval_uuid, "status": "approved_issued"}

    def hand_result(self, approval_uuid: str) -> dict | None:
        """The poller's result for a hand, or None if it has not answered."""
        return self.queue.read_result(approval_uuid)
