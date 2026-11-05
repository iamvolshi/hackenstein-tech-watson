"""RATTER — RATTER records independently. The independent record.

RATTER keeps its own hash-chained, tamper-evident, append-only log
of what PEEP saw — independent of the model's own account, and
independent of PEEP's SQLite store. If the model says one thing and
RATTER's log says another, RATTER's log is the record that stands.

There is no original RATTER codebase to copy: ``iamvolshi/RATTER``
is an empty shell and ``ArchePersona/ratter`` does not exist
(checked 2026-11-05). This is the first real implementation, built
in Scribe. The brief described a TypeScript service with an
in-memory store; an independent record that vanishes on restart is
not a record, so Scribe's RATTER is durable from the start: a JSONL
file on disk, one hash-chained entry per line, surviving restarts.

Each entry carries the previous entry's hash, so editing any line —
or deleting one — breaks the chain, and :func:`verify` says so.
"""

from .record import RatterEntry, RatterLog, verify_file

__all__ = ["RatterEntry", "RatterLog", "verify_file"]
