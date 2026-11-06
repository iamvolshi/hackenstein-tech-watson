"""RATTER adapter — Scribe's glue to the REAL RATTER (CenturionOversight/ratter).

The real RATTER lives vendored at ``ratter/`` (verbatim copy, see
``ratter/PROVENANCE.md``). It is a TypeScript/React + Express telemetry
server; Scribe is Python. This module is the ONLY glue between them,
and it exposes the interface the pipeline has always used:

- ``RatterLog(path).append(event_dict)`` -> entry with ``.seq``
- ``RatterLog(path).verify()`` -> ``(ok, detail)``
- ``RatterLog(path).read_all()`` -> entries, oldest first

Every recorded event is a real RATTER v1.0.0 telemetry envelope
(``docs/event-contract.md``): ``schema_version`` ``"1.0.0"``,
``event_id``, ``event_type``, ``occurred_at``, ``runtime``,
``context.sequence_number``, ``source``, ``payload``, and
``integrity: {payload_hash, previous_chain_hash, chain_hash,
signature, signature_key_id}``. The observation itself (source,
endpoint, sender, text, when, kind, observer) is the envelope's
``payload``, verbatim — nothing about the observation is rewritten.

The Python <-> TypeScript boundary
----------------------------------
RATTER's live HTTP ingest (``/api/v1/telemetry/events``) CANNOT be the
boundary for Scribe: its flat envelope has a closed event-type
whitelist (SHERLOCK types only) and prohibits payload keys like
``text``/``message``, so a chat observation is rejected there. And
RATTER's stores are in-memory — the server keeps no durable log, so
even a successful POST would vanish on restart.

The boundary actually used is a subprocess: ``ratter_bridge.ts``
(next to this file) runs under Bun and imports RATTER's own modules
directly from the vendored copy:

- ``computePayloadHash`` / ``computeChainHash`` / ``generateSignature``
  from ``ratter/src/server/runtimeRegistry.ts`` — the v1.0.0 chain
  (payload hash = SHA-256 over canonical JSON; chain hash = SHA-256
  over ``prev_chain_hash|payload_hash|sequence_number``).
- ``checkIdempotency`` from
  ``ratter/src/server/telemetry/idempotency.ts`` — same event_id +
  same payload hash is a duplicate (append returns the existing
  entry, writes nothing); same event_id + different payload is a
  conflict (raises).

Verification runs the same way: the bridge recomputes every payload
hash and chain hash with RATTER's functions and walks the file in
order applying the checks RATTER's own server performs
(``server.ts`` ``/sessions/:id/integrity``: sequence continuity and
previous-chain-hash linkage; ``/events/:id/verify``: recomputed
payload hash). RATTER has no file-based verifier — its stores are
in-memory — so the file walk itself is adapter orchestration; the
hashes it compares are RATTER's. No hash, chain, or idempotency logic
is re-implemented in Python: Python only builds the envelope JSON,
writes the file, and reads the bridge's answers.

Durability: the JSONL file this log writes (one v1.0.0 envelope per
line, same path the pipeline has always passed, ``data/ratter.jsonl``)
IS the durable record. It survives restarts; a new ``RatterLog`` on
the same file resumes the chain where it left off.

Adaptations (where Scribe's shape differs from RATTER's native model)
----------------------------------------------------------------------
- Chain scope is the LOG FILE, not the session. RATTER natively
  chains per session (``store.ingestEvent`` links within a
  ``session_id``); Scribe has one RATTER log per data dir, so the
  chain runs across all endpoints in the file. ``context.session_id``
  still carries the chat endpoint, for filtering, not for chaining.
- ``event_type`` is ``scribe.chat.observed`` and ``event_category``
  ``integration`` — Scribe's own type, not one of RATTER's
  telemetry-route whitelist (that whitelist belongs to the flat
  envelope, which Scribe does not use).
- The signature is RATTER's ``generateSignature`` HMAC with RATTER's
  own hardcoded demo default secret (``ratter-secret-key-2026``) —
  exactly what RATTER's ``ingestEvent`` does when no signature is
  supplied. It is a tamper-evidence seal, not an identity: nothing
  here depends on it for authentication.
- Genesis previous-chain-hash is RATTER's:
  ``sha256:`` + 64 zeros (``store.ts``).

Requires Bun (``bun`` on PATH) at runtime: it executes RATTER's
TypeScript directly, no build step. If Bun is missing, ``append`` and
``verify`` raise ``RuntimeError`` saying so instead of silently
falling back to a Python re-implementation.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "sha256:" + "0" * 64
RUNTIME_ID = "scribe"
RUNTIME_INSTANCE_ID = "scribe-local"
EVENT_TYPE = "scribe.chat.observed"
EVENT_CATEGORY = "integration"
SIGNATURE_KEY_ID = "scribe-local-2026"
_BRIDGE = Path(__file__).resolve().parent / "ratter_bridge.ts"


def _utcnow_iso() -> str:
    """UTC timestamp, ISO-8601 with Z — the envelope's received_at."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _run_bridge(command: str, request: dict) -> dict:
    """One bridge call: JSON in on stdin, JSON out on stdout."""
    bun = shutil.which("bun")
    if bun is None:
        raise RuntimeError(
            "RATTER needs Bun (https://bun.sh) on PATH to run its own "
            "TypeScript verify/chain code; refusing to re-implement it "
            "in Python. Install Bun and retry."
        )
    proc = subprocess.run(
        [bun, str(_BRIDGE), command],
        input=json.dumps(request),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"ratter_bridge {command} failed: {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return json.loads(proc.stdout)


@dataclass(frozen=True)
class RatterEntry:
    """One RATTER record — a PEEP observation, independently logged.

    ``seq`` / ``prev_hash`` / ``hash`` are the pipeline-facing names
    for the envelope's ``context.sequence_number``,
    ``integrity.previous_chain_hash`` and ``integrity.chain_hash``.
    ``envelope`` is the full v1.0.0 telemetry envelope as stored.
    """

    seq: int
    when: str
    event_id: str
    source: str
    endpoint: str
    sender: str
    text: str
    kind: str
    observer: str
    prev_hash: str
    hash: str
    capture: str = "dom"  # "typed" | "bus" | "dom"; pre-capture entries are "dom"
    envelope: dict = field(default_factory=dict, repr=False)

    def to_dict(self) -> dict:
        """Flat dict — what ``scribe.curator_file.file_ratter_log`` reads."""
        return {
            "seq": self.seq,
            "when": self.when,
            "event_id": self.event_id,
            "source": self.source,
            "endpoint": self.endpoint,
            "sender": self.sender,
            "text": self.text,
            "kind": self.kind,
            "observer": self.observer,
            "capture": self.capture,
            "prev_hash": self.prev_hash,
            "hash": self.hash,
        }

    @classmethod
    def from_envelope(cls, envelope: dict) -> "RatterEntry":
        payload = envelope.get("payload", {})
        integrity = envelope.get("integrity", {})
        return cls(
            seq=envelope["context"]["sequence_number"],
            when=payload.get("when", envelope.get("occurred_at", "")),
            event_id=envelope["event_id"],
            source=payload.get("source", ""),
            endpoint=payload.get("endpoint", ""),
            sender=payload.get("sender", ""),
            text=payload.get("text", ""),
            kind=payload.get("kind", ""),
            observer=payload.get("observer", ""),
            prev_hash=integrity.get("previous_chain_hash", ""),
            hash=integrity.get("chain_hash", ""),
            capture=payload.get("capture", "dom"),
            envelope=envelope,
        )


class RatterLog:
    """The independent record: one JSONL file of v1.0.0 envelopes."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch()

    # -- reading -------------------------------------------------------

    def _read_envelopes(self) -> list[dict]:
        """Every stored envelope, oldest first. An empty file is no record."""
        envelopes = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                envelopes.append(json.loads(line))
        return envelopes

    def read_all(self) -> list[RatterEntry]:
        """Every entry, oldest first."""
        return [RatterEntry.from_envelope(e) for e in self._read_envelopes()]

    # -- writing -------------------------------------------------------

    def append(self, event: dict) -> RatterEntry:
        """Log one observed event as a v1.0.0 envelope. Returns the entry.

        The hashes come from RATTER's own code via the bridge — this
        method never computes a hash itself. A duplicate event_id with
        the same payload returns the existing entry and writes nothing
        (RATTER idempotency); the same event_id with different content
        raises ValueError (conflict).
        """
        existing = self._read_envelopes()
        seq = len(existing) + 1
        prev_hash = (
            existing[-1]["integrity"]["chain_hash"] if existing else GENESIS
        )
        envelope = {
            "schema_version": "1.0.0",
            "event_id": event["event_id"],
            "event_type": EVENT_TYPE,
            "event_category": EVENT_CATEGORY,
            "severity": "info",
            "occurred_at": event["when"],
            "received_at": _utcnow_iso(),
            "runtime": {
                "runtime_id": RUNTIME_ID,
                "instance_id": RUNTIME_INSTANCE_ID,
                "environment": "development",
                "public_version": "0.1.0",
            },
            "context": {
                "session_id": event["endpoint"],
                "sequence_number": seq,
                "correlation_id": event["event_id"],
                "trace_id": f"scribe:{event['event_id']}",
            },
            "source": {
                "component_category": "scribe-observer",
                "component_reference": "scribe.pipeline.observe",
            },
            "subject": {
                "type": "chat_endpoint",
                "reference": event["endpoint"],
            },
            "payload": dict(event),
            "classification": {
                "sensitivity": "internal",
                "retention_class": "standard",
                "tags": ["scribe", "chat-observation"],
            },
            "integrity_status": "verified",
        }
        sealed = _run_bridge(
            "seal",
            {
                "payload": envelope["payload"],
                "previous_chain_hash": prev_hash,
                "sequence_number": seq,
                "existing": [
                    {
                        "eventId": e["event_id"],
                        "payloadHash": e["integrity"]["payload_hash"],
                    }
                    for e in existing
                ],
            },
        )
        if sealed["status"] == "duplicate":
            for entry in self.read_all():
                if entry.event_id == event["event_id"]:
                    return entry
            raise RuntimeError("bridge reported duplicate but none found")
        if sealed["status"] == "conflict":
            raise ValueError(
                f"event_id {event['event_id']} already recorded with "
                "different content (RATTER idempotency conflict)"
            )
        envelope["integrity"] = {
            "payload_hash": sealed["payload_hash"],
            "previous_chain_hash": prev_hash,
            "chain_hash": sealed["chain_hash"],
            "signature": sealed["signature"],
            "signature_key_id": SIGNATURE_KEY_ID,
        }
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(envelope) + "\n")
        return RatterEntry.from_envelope(envelope)

    # -- verification --------------------------------------------------

    def verify(self) -> tuple[bool, str]:
        """Verify the whole chain with RATTER's own code. (True, ...) or (False, reason)."""
        result = _run_bridge("verify", {"events": self._read_envelopes()})
        return bool(result["ok"]), str(result["detail"])


def verify_file(path: str | Path) -> tuple[bool, str]:
    """Verify the RATTER log at ``path``. A missing file is empty, not broken."""
    path = Path(path)
    if not path.exists():
        return True, "chain ok: 0 entries"
    return RatterLog(path).verify()
