"""Watson adapter — WATSON tells the investigation, in prose.

WATSON is the certified investigation engine: given evidence, it
runs the Native SHERLOCK–Watson Protocol (create investigation,
submit evidence, run it) and returns a conclusion — a human-readable
summary, a confidence, claims with supporting evidence, and
citations for each claim. Sherlock works the case; Watson tells it.

The telling here is the deterministic one: Watson's own
``EvidenceAnalyzer`` (one supported claim per evidence item, a prose
summary built from the claims, confidence from the claim count).
No model is involved and no API key exists — the model-backed
``LlmAnalyzer`` in the vendored tree is a socket, not wired (same
standing as ELLE's CognitiveProvider socket).

The boundary actually used is a subprocess: ``watson_bridge.ts``
runs the vendored SDK under Bun (same pattern as
``ratter_bridge.ts``). Requires Bun (``bun`` on PATH) at runtime
and ``npm install`` + ``npm run build`` inside ``../watson`` first
(the SDK's workspace imports resolve to each package's ``dist/``).
If Bun is missing, ``tell`` raises ``RuntimeError`` saying so
instead of silently falling back to a Python re-implementation —
the telling must come from Watson's own code, or not at all.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

_BRIDGE = Path(__file__).resolve().parent / "watson_bridge.ts"


def _run_bridge(command: str, request: dict) -> dict:
    """One bridge call: JSON in on stdin, JSON out on stdout."""
    bun = shutil.which("bun")
    if bun is None:
        raise RuntimeError(
            "WATSON needs Bun (https://bun.sh) on PATH to run its own "
            "TypeScript SDK; refusing to re-implement it in Python. "
            "Install Bun and retry."
        )
    proc = subprocess.run(
        [bun, str(_BRIDGE), command],
        input=json.dumps(request),
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"watson_bridge {command} failed: "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    return json.loads(proc.stdout)


def tell(evidence: list[dict]) -> dict:
    """Run one Watson investigation over the given evidence.

    ``evidence`` is a list of ``{"source": ..., "content": ...}`` —
    the filed chat observations, verbatim. Returns Watson's
    conclusion: ``investigation_id``, ``summary`` (prose),
    ``confidence``, ``claims`` (each with ``text`` / ``status`` /
    ``confidence``), and ``citations`` (claim id -> evidence
    reference). An empty evidence list is refused by the SDK
    itself ("Cannot run investigation with no evidence") — the
    error surfaces, it is not papered over.
    """
    return _run_bridge("tell", {"evidence": evidence})


def health() -> dict:
    """Check the vendored Watson SDK constructs and answers health."""
    return _run_bridge("health", {})
