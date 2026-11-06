# Phase 6 — Hands: ROSIE — hands check

**Date:** 2026-11-05. **Branch:** `assembly-phase-6`. **Exit: GREEN.**
**Suite at exit:** 85 passed, 0 failed (`python3 -m pytest`; baseline 72 + 13 new).

## What changed (Scribe glue + tests only — `rosie/` and `rosie-queue/` untouched)

- **`tests/test_rosie_phase6.py` — new.** 13 tests: the queue round-trip
  through a local poller stand-in, a failing command's exit code, a
  poll timeout, the approval-policy matrix at the policy layer, the
  adapter's refusal when the runtime is unavailable, the read-only /
  mutating split measured on the vendored source, and the two halves
  staying separate. The file also holds `run_poller_stand_in_once()`,
  the one poller stand-in used by both the tests and the check script.
- **No production code changed.** The queue half (`RosieQueue`) and the
  adapter's lazy runtime (`RosieRuntime`) already had the shape Phase 6
  needed; this phase proved them rather than rebuilding them. The
  approval default stays `ask`.

## What was proven (measured, fresh temp dirs, 2026-11-05)

Run: `python3 /tmp/phase6_hands_check.py` from the repo root
(throwaway script, not committed — the procedure is below so it can
be re-run). **44/44 checks passed.** All content fictional; nothing
from any real command history was touched, and the vendored
`rosie-queue/commands/` tree was never used as a live queue.

### (a–c) The queue half end to end, locally

One command, `echo alive`, issued through `RosieQueue` into a scratch
queue dir in `/tmp` with cwd a scratch workspace and timeout 30:

- Pending file exists with exactly the JSON shape
  `{cmd, cwd, timeout}`; `cmd` is the issued command, `cwd` the
  scratch workspace, `timeout` 30; the UUID is in `queue.pending()`;
  `read_result()` is `None` before the poller runs, and `poll()`
  with no result times out to `None`.
- The poller stand-in executed exactly that one pending command,
  consumed the pending file, and dropped a well-formed result into
  `done/` with exactly the keys
  `{exit, stdout, stderr, finished_at, cmd, uuid}` and a set
  `finished_at`.
- `poll()` returned it: uuid and cmd matching the issued command,
  exit code 0, stdout `alive`, stderr empty. A second command,
  `exit 3`, came back with exit code 3 — failures report honestly,
  not as success.

**What the local poller stand-in is:** a stand-in, not the Windows
poller. It mirrors the documented protocol exactly — pick up
`pending/<uuid>.json`, execute it in the bounded workspace with the
timeout from the JSON, drop the result JSON into `done/<uuid>.json`
— but it runs `/bin/sh` in a scratch workspace here, where the real
poller runs PowerShell on Darren's Windows box. What is proven is
the transport: the JSON shapes and the pending/ → done/ handoff.
What is **not** proven until a real command runs through Darren's
box: the Windows poller picking up a pending file, PowerShell
executing it, and the result landing in `done/` on his machine.
The vendored sample pair (`SAMPLE-alive.json`, `Write-Output
'alive'` → exit 0, stdout `alive`) still matches the protocol and
is asserted in the suite.

### (d) The approval policy works — at the layer that actually exists here

The vendored runtime is **unavailable in this VM**, and that is
reported plainly, not faked: `RosieRuntime.available` is `False`,
`unavailable_reason` is
`ModuleNotFoundError: No module named 'pydantic'`. Python here is
3.12.3; the Strands/AWS agent path (strands-agents, litellm,
google-adk, AWS credentials, Python 3.14+) is deferred and out of
scope, as the plan says — it was not attempted.

The gate was therefore proven at the two layers that do exist:

1. **The vendored policy module itself.** `rosie/wrapper/policy.py`
   is pure stdlib, so it loads by file path even though the package
   `__init__` pulls pydantic in through `tools`. Measured:
   - Under `ask` (the default): `is_auto_approved("write")` and
     `is_auto_approved("shell")` are both `False`.
   - Answering `n` at the prompt → `request_approval` returns
     `False`, mode stays `ask`; an interrupted prompt (EOF) →
     `False` with `[DENIED] (interrupted)`; answering `y` →
     `True`, mode stays `ask`; answering `a` → `True` and the mode
     upgrades to `yolo` for the rest of the session.
   - `auto-write`: write auto-approved, shell not. `yolo`: both
     auto-approved. Auto-approved paths never prompt (asserted with
     a prompt that would raise).
   - The prompt itself prints `[APPROVAL REQUIRED]`, the
     description, and `[y]es / [N]o / [a]lways` — the user sees
     what is being asked before anything runs.
2. **The adapter's refusal.** With the runtime unavailable, a
   mutating call through `RosieRuntime` raises `RuntimeError:
   ROSIE runtime unavailable: ModuleNotFoundError: No module named
   'pydantic'` — `write_file` and `run_shell` both refused, and no
   file was created by the refused write. A mutating call does not
   execute silently without approval; here it does not execute at
   all. The adapter default policy is `ask` (`policy_name ==
   "ask"`).

### (e) Read-only tools run freely under any policy — by construction

Measured on the vendored source (`rosie/wrapper/tools.py`,
AST-checked): none of the seven read-only tools —
`list_directory`, `search_workspace`, `inspect_file`,
`preview_write_file`, `inspect_git_status`, `inspect_git_diff`,
`inspect_git_log` — calls `request_approval`, so under any policy,
`ask` included, they run without a prompt. All five mutating tools
— `write_file`, `apply_patch`, `run_shell`, `move_path`,
`delete_path` — do consult it. That is the design, verified, not
assumed.

Honest limit, stated plainly: the read-only tools **cannot be
executed in this VM** either, because `tools.py` imports pydantic
at module top (line 31) — the module fails to import before any
tool runs. The adapter's `list_directory` raises the same
unavailable `RuntimeError` as the mutating calls. Read-only
execution is proven only where the runtime imports; here the proof
is the source-level gate split plus the honest refusal.

### (f) The two halves stay separate

- `git status --porcelain -- rosie rosie-queue` is empty: no edits
  under either vendored tree.
- The queue works while the runtime is unavailable — `RosieQueue`
  needs no pydantic, no runtime, no policy. The queue half is the
  transport; the runtime half is the tools behind the policy; the
  adapter keeps them in separate classes and never mixes them.

## How to re-run

```python
# 1. Queue round-trip on fresh temp dirs (never the vendored tree):
from scribe.rosie_adapter import RosieQueue
queue = RosieQueue("/tmp/phase6-queue")          # scratch dir
cmd_id = queue.issue("echo alive",
                     cwd="/tmp/phase6-workspace", timeout=30)
queue.pending()          # -> [cmd_id]

# 2. One poller pass (stand-in; /bin/sh here, PowerShell on Darren's box):
from tests.test_rosie_phase6 import run_poller_stand_in_once
run_poller_stand_in_once("/tmp/phase6-queue", "/tmp/phase6-workspace")

# 3. The verified result:
result = queue.poll(cmd_id, timeout=5)
# -> {"exit": 0, "stdout": "alive\n", "stderr": "",
#     "finished_at": "<utc iso>", "cmd": "echo alive", "uuid": cmd_id}

# 4. The approval gate (policy module loads by file path):
from tests.test_rosie_phase6 import load_policy_module
policy = load_policy_module()
ask = policy.ApprovalPolicy(policy.ExecutionPolicy.ASK)
ask.is_auto_approved("write")   # -> False
ask.is_auto_approved("shell")   # -> False
# ask.request_approval("write", "...") prompts on stdin;
# "n" or EOF -> False, "y" -> True, "a" -> True + mode becomes yolo.

# 5. The adapter's honest refusal:
from scribe.rosie_adapter import RosieRuntime
runtime = RosieRuntime("/tmp/phase6-workspace", policy="ask")
runtime.available            # -> False (this VM: no pydantic)
runtime.unavailable_reason   # -> "ModuleNotFoundError: No module named 'pydantic'"
runtime.write_file("x.txt", "hi")   # -> raises RuntimeError, creates nothing
```

Or run the throwaway script that does all of the above and asserts
every number: `python3 /tmp/phase6_hands_check.py` (the script was
not committed; the procedure above is the durable record). It prints
`44/44 checks passed`.

## What did not fit / follow-ups

- **The runtime half is unproven by execution, not by choice.**
  `RosieRuntime` is unavailable here (`pydantic` missing) and the
  Strands/AWS path is deferred by the plan. The policy gate is
  proven at the policy module and the adapter refusal; the actual
  tools running — read-only freely, mutating only after approval —
  still needs an environment where the runtime imports. That is the
  next environment question, not a code gap: no Scribe code stands
  in the way.
- **The Windows poller is unproven.** The local stand-in proves the
  transport; the real poller on Darren's box has not picked up a
  Scribe-issued command yet. That is the first live cut, and it
  needs Darren — a real command through the queue is his box doing
  work, not a step to take for him.
- **No defect found in the vendored trees.** Nothing under `rosie/`
  or `rosie-queue/` was edited; the only new file is
  `tests/test_rosie_phase6.py`, plus this note. The 19 pending + 19
  done real command JSONs from Darren's box were never copied in
  and never looked for — only the README, the directory structure,
  and the one `Write-Output 'alive'` sample pair, as before.
- **No live observation, no model.** The issued commands are
  fictional no-ops in scratch dirs. Phase 7 (first live cut) still
  needs the Phase 2 gate — Darren's observation acknowledgment —
  and Phase 8 stays design-only.
