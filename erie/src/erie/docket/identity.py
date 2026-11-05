"""Deterministic ERIE Docket identity.

  docket_id = "docket_" + sha256(target + "|" + sorted member evidence ids + "|"
                                 retrieval_context_id + "|" + parent_docket_id + "|"
                                 revision + "|" + schema_version)[:16]

A Docket id is derived from the stable structural inputs of the compilation:

- the retrieval target
- the canonical member evidence id set
- the retrieval context id, if any
- the parent Docket id, if any
- the revision
- the schema version

No UUIDs, no wall-clock time, no runtime state, no evidence content. The same
structural compilation always produces the same id — identical compilations
collapse. Changed membership changes the id (a distinct Docket, or a
revisioned child when the parent is preserved). Display order never matters:
member ids are sorted before hashing.
"""

from __future__ import annotations

from erie.docket.exceptions import DocketIdentityError
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "DOCKET_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "canonical_docket_id",
    "is_docket_id",
]

DOCKET_PREFIX = "docket_"
IDENTITY_HASH_LENGTH = 16
SCHEMA_VERSION = 1
SEPARATOR = "|"


def _canonical_members(member_evidence_ids: tuple[str, ...]) -> tuple[str, ...]:
    raw = tuple(str(m).strip() for m in member_evidence_ids)
    if any(not m for m in raw):
        raise DocketIdentityError(
            "Member evidence ids must be non-empty for docket_id derivation."
        )
    return tuple(sorted(set(raw)))


def is_docket_id(did: str | None) -> bool:
    """True if ``did`` carries the ERIE Docket ``docket_`` prefix."""
    return bool(did) and isinstance(did, str) and did.startswith(DOCKET_PREFIX)


def canonical_docket_id(
    target: str,
    member_evidence_ids: tuple[str, ...],
    *,
    retrieval_context_id: str | None = None,
    parent_docket_id: str | None = None,
    revision: int = 1,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic Docket id from the structural compilation inputs.

    The member set is canonicalized (trimmed, deduplicated, sorted) before
    hashing, so display order and duplicates never affect the identity.

    Note: members are joined with the ``|`` separator. Member ids are
    evidence ids (``source|location|timestamp`` shape) in practice, over
    which this encoding is injective; free-form member strings containing
    the separator are not disambiguated. ``retrieval_context_id`` and
    ``parent_docket_id`` must not contain the separator (enforced above).
    """
    normalized = str(target).lower().strip()
    if not normalized:
        raise DocketIdentityError(
            "Retrieval target is required for docket_id derivation."
        )
    if SEPARATOR in normalized:
        raise DocketIdentityError(
            "Retrieval target must not contain the identity separator "
            f"{SEPARATOR!r}: {target!r}."
        )
    members = _canonical_members(member_evidence_ids)

    context = str(retrieval_context_id).strip() if retrieval_context_id else ""
    if retrieval_context_id is not None and not context:
        raise DocketIdentityError(
            "retrieval_context_id must be a non-empty id when provided."
        )
    if SEPARATOR in context:
        raise DocketIdentityError(
            "retrieval_context_id must not contain the identity separator "
            f"{SEPARATOR!r}: {retrieval_context_id!r}."
        )
    parent = str(parent_docket_id).strip() if parent_docket_id else ""
    if parent_docket_id is not None and not parent:
        raise DocketIdentityError(
            "parent_docket_id must be a non-empty id when provided."
        )
    if SEPARATOR in parent:
        raise DocketIdentityError(
            "parent_docket_id must not contain the identity separator "
            f"{SEPARATOR!r}: {parent_docket_id!r}."
        )
    if revision < 1:
        raise DocketIdentityError(
            "Revision must be >= 1 for docket_id derivation."
        )

    payload = (
        f"{normalized}{SEPARATOR}"
        + SEPARATOR.join(members)
        + f"{SEPARATOR}{context}{SEPARATOR}{parent}{SEPARATOR}"
        + f"{revision}{SEPARATOR}{schema_version}"
    )
    return f"{DOCKET_PREFIX}{_truncate(_sha256_hex(payload))}"