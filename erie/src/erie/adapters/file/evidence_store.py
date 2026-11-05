"""File-backed durable :class:`~erie.api.evidence.EvidenceStore`.

A first-party durable implementation of the public ``EvidenceStore`` contract
that preserves evidence across process restart. Records are ERIE ``Evidence``
and are never serialized by consuming applications; ERIE owns evidence and
evidence durability.

Persistence format:

  - deterministic, versioned, inspectable JSON (no pickle, no opaque runtime
    state)
  - records sorted by a canonical key (source, location, acquired_at, content)
  - each record carries a content fingerprint anchor that is verified on load
    so corrupted content is rejected rather than silently repaired

Semantics match :class:`erie.adapters.memory.evidence_store.MemoryEvidenceStore`:
records are keyed by :class:`EvidenceReference`, ``put`` overwrites by
reference, ``get`` raises ``KeyError`` for unknown references, and ``find``
performs a case-insensitive substring match over content in deterministic
order.

One deliberate difference: metadata is persisted as JSON, so it is
normalized through a JSON round-trip on ``put`` (non-string dict keys
become strings, tuples become lists, NaN is rejected). The memory store
keeps metadata by deepcopy instead.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet, EvidenceStore
from erie.evidence import content_fingerprint as _content_fingerprint
from erie.shared.durable import durable_atomic_replace, read_published_text
from erie.shared.filelock import exclusive_file_lock

__all__ = [
    "EvidenceStoreError",
    "FileEvidenceStore",
    "FORMAT_NAME",
    "SCHEMA_VERSION",
]

FORMAT_NAME = "erie.evidence.store"
SCHEMA_VERSION = 1


class EvidenceStoreError(Exception):
    """Raised when durable evidence persistence data is invalid or corrupt."""


def _iso(value: datetime) -> str:
    return value.isoformat()


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value}.")


def _parse_iso(value: Any) -> datetime:
    if not isinstance(value, str):
        raise EvidenceStoreError("evidence reference acquired_at must be a string.")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise EvidenceStoreError(
            f"evidence reference acquired_at is invalid: {value!r}."
        ) from None


def _reference_key(reference: EvidenceReference) -> tuple[str, str, str]:
    return (reference.source_id, reference.location, _iso(reference.acquired_at))


def _record_key(record: dict[str, Any]) -> tuple[str, str, str, str]:
    reference = record["reference"]
    return (
        reference["source_id"],
        reference["location"],
        reference["acquired_at"],
        record["content"],
    )


def _evidence_to_record(evidence: Evidence) -> dict[str, Any]:
    """Serialize an :class:`Evidence` into a deterministic JSON-ready record."""
    if not isinstance(evidence, Evidence):
        raise EvidenceStoreError("durable store requires an Evidence record.")
    if not isinstance(evidence.content, str):
        raise EvidenceStoreError("evidence content must be a string.")

    reference = evidence.reference
    if not isinstance(reference, EvidenceReference):
        raise EvidenceStoreError("evidence reference must be an EvidenceReference.")
    if (
        not isinstance(reference.source_id, str)
        or not reference.source_id.strip()
        or not isinstance(reference.location, str)
        or not reference.location.strip()
    ):
        raise EvidenceStoreError(
            "evidence reference requires non-empty string source_id and location."
        )
    if not isinstance(reference.acquired_at, datetime):
        raise EvidenceStoreError("evidence reference requires an acquired_at datetime.")

    if not isinstance(evidence.metadata, dict):
        raise EvidenceStoreError("evidence metadata must be an object.")
    try:
        metadata = json.loads(json.dumps(evidence.metadata, allow_nan=False))
    except (TypeError, ValueError):
        raise EvidenceStoreError(
            "evidence metadata must be JSON-serializable for durable storage."
        ) from None

    return {
        "content": evidence.content,
        "fingerprint": _content_fingerprint(evidence.content).value,
        "reference": {
            "source_id": reference.source_id,
            "location": reference.location,
            "acquired_at": _iso(reference.acquired_at),
        },
        "metadata": metadata,
    }


def _record_to_evidence(record: Any) -> Evidence:
    """Deserialize a persisted record into a validated :class:`Evidence`."""
    if not isinstance(record, dict):
        raise EvidenceStoreError("evidence record must be an object.")

    content = record.get("content")
    if not isinstance(content, str):
        raise EvidenceStoreError("evidence record content must be a string.")

    reference_data = record.get("reference")
    if not isinstance(reference_data, dict):
        raise EvidenceStoreError("evidence record reference must be an object.")

    source_id = reference_data.get("source_id")
    location = reference_data.get("location")
    if not isinstance(source_id, str) or not source_id:
        raise EvidenceStoreError("evidence record source_id is invalid.")
    if not isinstance(location, str) or not location:
        raise EvidenceStoreError("evidence record location is invalid.")
    acquired_at = _parse_iso(reference_data.get("acquired_at"))

    metadata = record.get("metadata")
    if not isinstance(metadata, dict):
        raise EvidenceStoreError("evidence record metadata must be an object.")

    fingerprint = record.get("fingerprint")
    if not isinstance(fingerprint, str) or not fingerprint:
        raise EvidenceStoreError("evidence record fingerprint is invalid.")
    if _content_fingerprint(content).value != fingerprint:
        raise EvidenceStoreError(
            "evidence record content does not match its fingerprint (corrupted)."
        )

    return Evidence(
        content=content,
        reference=EvidenceReference(
            source_id=source_id, location=location, acquired_at=acquired_at
        ),
        metadata=dict(metadata),
    )


def _snapshot_evidence(evidence: Evidence) -> Evidence:
    """Copy an Evidence record and its JSON-compatible metadata tree."""
    return _record_to_evidence(_evidence_to_record(evidence))


class FileEvidenceStore(EvidenceStore):
    """A durable :class:`EvidenceStore` backed by a single JSON file.

    The store is loaded from ``path`` on open and rewritten atomically on every
    ``put`` (write to a sibling temporary file, then atomic replace), so a
    successful ``put`` never leaves a partially written record.

    Puts from independent instances (or processes) are serialized on an
    exclusive lock file beside the store and reconcile against the *current
    durable state* before publishing: a stale instance adopts records
    another instance persisted instead of silently deleting them.  The
    in-memory state is updated only after the durable write succeeds, so a
    failed ``put`` leaves the store exactly as it was.
    """

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._records: dict[EvidenceReference, Evidence] = {}
        if self._path.exists():
            self._load()

    def put(self, evidence: Evidence) -> None:
        """Persist an evidence record, overwriting by reference.

        The put is serialized across independent instances on an exclusive
        lock file beside the store and always reconciles against the
        current durable state before publishing, so a stale instance never
        silently deletes a record another instance persisted. (Overwriting
        an existing reference with new content remains the contract.) The
        in-memory state is updated only after the durable write succeeds,
        so a failed ``put`` leaves the store exactly as it was: ``get`` and
        ``find`` never report a record that was not durably written.
        """
        snapshot = _snapshot_evidence(evidence)
        lock_path = self._path.with_name(self._path.name + ".lock")
        with exclusive_file_lock(lock_path):
            if self._path.exists():
                self._load()
            staged = dict(self._records)
            staged[snapshot.reference] = snapshot
            self._persist(staged)
            self._records = staged

    def get(self, reference: EvidenceReference) -> Evidence:
        """Retrieve an evidence record by its reference.

        Raises ``KeyError`` when no record exists for the reference.
        """
        return _snapshot_evidence(self._records[reference])

    def find(self, query: str) -> EvidenceSet:
        """Find evidence whose content contains ``query`` (case-insensitive).

        Matches are returned in deterministic order.
        """
        normalized = str(query).casefold()
        return EvidenceSet(
            items=tuple(
                _snapshot_evidence(evidence)
                for evidence in self._records.values()
                if normalized in evidence.content.casefold()
            )
        )

    def _persist(self, records: dict[EvidenceReference, Evidence]) -> None:
        persisted = sorted(
            (_evidence_to_record(evidence) for evidence in records.values()),
            key=_record_key,
        )
        payload: dict[str, Any] = {
            "format": FORMAT_NAME,
            "schema_version": SCHEMA_VERSION,
            "records": persisted,
        }
        text = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
        # Concurrent writers must not share one temporary path: two saves
        # writing the same sibling ``.tmp`` can interleave and publish a torn
        # store. Each write gets a per-writer unique temporary file, so every
        # ``os.replace`` publishes one whole, self-consistent document.
        # Durable atomic publication (OCME 014): unique temp, write,
        # flush, fsync the contents, atomic replace, then best-available
        # directory durability — all before this save reports success.
        try:
            durable_atomic_replace(self._path, text.encode("utf-8"))
        except OSError as exc:
            raise EvidenceStoreError(
                f"cannot persist evidence store {self._path}: {exc}") from None

    def _load(self) -> None:
        try:
            raw = read_published_text(self._path)
        except OSError as exc:
            raise EvidenceStoreError(
                f"cannot read evidence store {self._path}: {exc}"
            ) from None
        try:
            data = json.loads(raw, parse_constant=_reject_json_constant)
        except ValueError as exc:
            raise EvidenceStoreError(
                f"evidence store {self._path} is malformed: {exc}"
            ) from None

        if not isinstance(data, dict) or data.get("format") != FORMAT_NAME:
            raise EvidenceStoreError(
                f"evidence store {self._path} has an unsupported format."
            )
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise EvidenceStoreError(
                f"evidence store {self._path} has unsupported schema version "
                f"{version!r}; expected {SCHEMA_VERSION}."
            )
        records = data.get("records")
        if not isinstance(records, list):
            raise EvidenceStoreError("evidence store records must be a list.")

        loaded: dict[EvidenceReference, Evidence] = {}
        for record in records:
            evidence = _record_to_evidence(record)
            if evidence.reference in loaded:
                raise EvidenceStoreError(
                    "evidence store contains a duplicate reference record."
                )
            loaded[evidence.reference] = evidence
        self._records = loaded
