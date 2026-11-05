"""File-backed durable :class:`~erie.docket.repository.DocketRepository`.

A first-party durable implementation of the Docket repository contract that
preserves Docket records across process restart. Records are immutable ERIE
Dockets and are never serialized by consuming applications; ERIE owns Docket
durability.

Persistence format:

  - deterministic, versioned, inspectable JSON (no pickle, no opaque runtime
    state), keyed by ``docket_id`` in a single file
  - records are deserialized through the serialization boundary, which
    re-validates Docket invariants, identity consistency, and link validity,
    so a corrupted or forged store file fails clearly on load
  - rewritten atomically on every save (write to a sibling temporary file,
    then atomic replace), so a successful save never leaves a partially
    written record

Semantics match the contract: Dockets are immutable; saving the same Docket
twice is idempotent; saving different content under an existing ``docket_id``
raises :class:`~erie.docket.exceptions.DocketConflictError`; missing Dockets
return ``None``; listing is deterministic in ``docket_id`` ascending order.
Parent references are stored and validated as references only — parent
existence is not enforced by this implementation.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from erie.docket.exceptions import DocketConflictError, DocketRepositoryError
from erie.docket.link_validation import validate_docket_links
from erie.docket.models import Docket
from erie.docket.repository import DocketRepository
from erie.docket.serialization import (
    FORMAT_NAME,
    SCHEMA_VERSION,
    docket_from_record,
    docket_to_record,
)
from erie.docket.validation import validate_docket
from erie.shared.durable import durable_atomic_replace, read_published_text
from erie.shared.filelock import exclusive_file_lock

__all__ = ["FileDocketRepository"]


class FileDocketRepository(DocketRepository):
    """A durable :class:`DocketRepository` backed by a single JSON file.

    The repository is loaded from ``path`` on open and rewritten atomically
    on every save. Records are validated on save (Docket model validity,
    identity consistency, and link validity) and on load.

    Saves from independent instances (or processes) are serialized on an
    exclusive lock file beside the store and reconcile against the
    *current durable state* before publishing: a stale instance adopts
    dockets another instance successfully persisted instead of silently
    deleting them.  Same id + same content stays idempotent; same id +
    different content raises ``DocketConflictError`` — never a silent
    overwrite.  The in-memory index is updated only after the durable
    write succeeds, so a failed save leaves the repository exactly as it
    was.
    """

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._dockets: dict[str, Docket] = {}
        if self._path.exists():
            self._load()

    def save(self, docket: Docket) -> None:
        """Persist an immutable Docket record.

        A save under an existing id is a no-op for identical content and a
        conflict (never an overwrite) for different content. Invalid Dockets
        and invalid Docket links are rejected before anything is written.
        The save is serialized across independent instances on an exclusive
        lock file beside the store and always reconciles against the
        current durable state before publishing, so a stale instance never
        silently deletes a record another instance wrote. The in-memory
        index is updated only after the durable write succeeds, so a failed
        save leaves the repository exactly as it was.
        """
        lock_path = self._path.with_name(self._path.name + ".lock")
        with exclusive_file_lock(lock_path):
            if self._path.exists():
                self._load()
            existing = self._dockets.get(docket.docket_id)
            if existing is not None:
                if existing == docket:
                    return
                raise DocketConflictError(
                    "docket_conflict: repository already contains "
                    f"docket_id {docket.docket_id!r} with different content."
                )

            result = validate_docket(docket)
            if not result:
                codes = ", ".join(issue.code for issue in result.issues)
                raise DocketRepositoryError(
                    f"cannot save Docket {docket.docket_id!r}: invalid Docket "
                    f"({codes})."
                )
            links = validate_docket_links(docket)
            if not links:
                codes = ", ".join(issue.code for issue in links.issues)
                raise DocketRepositoryError(
                    f"cannot save Docket {docket.docket_id!r}: invalid Docket "
                    f"links ({codes})."
                )

            staged = dict(self._dockets)
            staged[docket.docket_id] = docket
            self._persist(staged)
            self._dockets = staged

    def get(self, docket_id: str) -> Docket | None:
        """Load a Docket by id, or ``None`` when absent."""
        return self._dockets.get(docket_id)

    def list(self) -> tuple[Docket, ...]:
        """All stored Dockets in ``docket_id`` ascending order."""
        return tuple(
            self._dockets[docket_id]
            for docket_id in sorted(self._dockets)
        )

    def list_for_target(self, target: str) -> tuple[Docket, ...]:
        """Dockets for a target, normalized consistently with Docket creation.

        ``create_docket`` lowercases and strips targets, so the query is
        normalized the same way. No fuzzy or semantic matching is performed.
        """
        normalized = str(target).lower().strip()
        return tuple(
            docket for docket in self.list() if docket.target == normalized
        )

    def _persist(self, dockets: dict[str, Docket]) -> None:
        records: dict[str, dict[str, object]] = {}
        for docket_id in sorted(dockets):
            records[docket_id] = docket_to_record(dockets[docket_id])
        payload: dict[str, Any] = {
            "format": FORMAT_NAME,
            "schema_version": SCHEMA_VERSION,
            "dockets": records,
        }
        text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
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
            raise DocketRepositoryError(
                f"cannot persist docket store {self._path}: {exc}"
            ) from None

    def _load(self) -> None:
        try:
            raw = read_published_text(self._path)
        except OSError as exc:
            raise DocketRepositoryError(
                f"cannot read docket store {self._path}: {exc}"
            ) from None
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise DocketRepositoryError(
                f"docket store {self._path} is malformed: {exc}"
            ) from None

        if not isinstance(data, dict) or data.get("format") != FORMAT_NAME:
            raise DocketRepositoryError(
                f"docket store {self._path} has an unsupported format."
            )
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise DocketRepositoryError(
                f"docket store {self._path} has unsupported schema version "
                f"{version!r}; expected {SCHEMA_VERSION}."
            )
        dockets = data.get("dockets")
        if not isinstance(dockets, dict):
            raise DocketRepositoryError("docket store records must be an object.")

        loaded: dict[str, Docket] = {}
        for key, record in dockets.items():
            if not isinstance(key, str):
                raise DocketRepositoryError("docket store keys must be strings.")
            if not isinstance(record, dict):
                raise DocketRepositoryError(
                    f"docket store record {key!r} must be an object."
                )
            docket = docket_from_record(record)
            if docket.docket_id != key:
                raise DocketRepositoryError(
                    f"docket store key {key!r} does not match record "
                    f"docket_id {docket.docket_id!r}."
                )
            loaded[key] = docket
        self._dockets = loaded