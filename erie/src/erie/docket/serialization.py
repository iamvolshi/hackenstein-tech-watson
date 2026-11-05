"""ERIE Docket serialization boundary.

Explicit, schema-aware conversion between the immutable :class:`Docket` model
and JSON-ready records:

    docket_to_record(docket)      — Docket -> record (tuples become lists)
    docket_from_record(record)    — record -> Docket (lists become tuples)

The record shape is the Docket's own fields — nothing else is stored. No
evidence content, no generated answer text, no report bodies, and no computed
links (links are projected from the Docket). ``docket_from_record`` rebuilds
the Docket through its structural bounds and re-runs the existing Docket and
link validators, so identity-inconsistent or link-malformed records fail
clearly instead of entering the repository. Unknown record keys are ignored
explicitly — the boundary reads only known fields and never relies on raw
``asdict()`` alone.
"""

from __future__ import annotations

from collections.abc import Mapping

from erie.docket.exceptions import DocketRepositoryError
from erie.docket.link_validation import validate_docket_links
from erie.docket.models import Docket
from erie.docket.validation import validate_docket

__all__ = [
    "FORMAT_NAME",
    "SCHEMA_VERSION",
    "docket_from_record",
    "docket_to_record",
]

FORMAT_NAME = "erie.docket.store"
SCHEMA_VERSION = 1


def docket_to_record(docket: Docket) -> dict[str, object]:
    """Serialize a Docket into a deterministic, JSON-ready record.

    Structural conversion only: tuples become lists. Validation of the Docket
    is the repository boundary's responsibility, not this function's.
    """
    if not isinstance(docket, Docket):
        raise DocketRepositoryError("a Docket record requires a Docket.")
    return {
        "docket_id": docket.docket_id,
        "target": docket.target,
        "member_evidence_ids": list(docket.member_evidence_ids),
        "source_ids": list(docket.source_ids),
        "retrieval_context_id": docket.retrieval_context_id,
        "parent_docket_id": docket.parent_docket_id,
        "unresolved": list(docket.unresolved),
        "derived_output_ids": list(docket.derived_output_ids),
        "revision": docket.revision,
    }


def _string_list(record: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list):
        raise DocketRepositoryError(
            f"docket record {name} must be a list of strings."
        )
    if not all(isinstance(item, str) for item in value):
        raise DocketRepositoryError(
            f"docket record {name} must contain only strings."
        )
    return tuple(value)


def _optional_string(record: Mapping[str, object], name: str) -> str | None:
    value = record.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise DocketRepositoryError(
            f"docket record {name} must be a string when present."
        )
    return value


def docket_from_record(record: Mapping[str, object]) -> Docket:
    """Rebuild a validated Docket from a persisted record.

    Raises :class:`DocketRepositoryError` with a clear message when the record
    is malformed, fails the Docket's structural bounds, fails identity
    consistency, or fails link validation. Unknown keys are ignored.
    """
    if not isinstance(record, Mapping):
        raise DocketRepositoryError("a docket record must be an object.")

    docket_id = record.get("docket_id")
    target = record.get("target")
    if not isinstance(docket_id, str):
        raise DocketRepositoryError("docket record docket_id must be a string.")
    if not isinstance(target, str):
        raise DocketRepositoryError("docket record target must be a string.")

    revision = record.get("revision")
    if not isinstance(revision, int) or isinstance(revision, bool):
        raise DocketRepositoryError("docket record revision must be an integer.")

    try:
        docket = Docket(
            docket_id=docket_id,
            target=target,
            member_evidence_ids=_string_list(record, "member_evidence_ids"),
            source_ids=_string_list(record, "source_ids"),
            retrieval_context_id=_optional_string(record, "retrieval_context_id"),
            parent_docket_id=_optional_string(record, "parent_docket_id"),
            unresolved=_string_list(record, "unresolved"),
            derived_output_ids=_string_list(record, "derived_output_ids"),
            revision=revision,
        )
    except ValueError as exc:
        raise DocketRepositoryError(
            f"docket record violates Docket invariants: {exc}"
        ) from None

    result = validate_docket(docket)
    if not result:
        codes = ", ".join(issue.code for issue in result.issues)
        raise DocketRepositoryError(
            f"docket record failed Docket validation: {codes}."
        )
    links = validate_docket_links(docket)
    if not links:
        codes = ", ".join(issue.code for issue in links.issues)
        raise DocketRepositoryError(
            f"docket record failed link validation: {codes}."
        )
    return docket