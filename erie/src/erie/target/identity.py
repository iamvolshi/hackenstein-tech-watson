"""Deterministic target-centered cognition identity.

  intent_id     = "intent_"     + sha256(description + "|" + kind + "|" + schema_version)[:16]
  criterion_id  = "criterion_"  + sha256(target_id + "|" + description + "|" + schema_version)[:16]
  target_id     = "target_"     + sha256(intent_id + "|" + sorted criterion descriptions + "|" + schema_version)[:16]
  workspace_id  = "workspace_"  + sha256(workspace_name + "|" + schema_version)[:16]
  seed_id       = "seed_"       + sha256(target_id + "|" + requested_operation + "|" + schema_version)[:16]
  pad_id        = "pad_"        + sha256(target_id + "|" + schema_version)[:16]
  scratch_id    = "scratch_"    + sha256(target_id + "|" + ordinal + "|" + kind + "|" + content + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state. Results are reproducible
from identical inputs. Identical intents, criteria, and targets collapse into
identical ids — the working set is idempotent. Identical scratch entries
collapse too: the pad never duplicates an observation.
"""

from __future__ import annotations

from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)
from erie.target.exceptions import TargetIdentityError
from erie.target.models import IntentKind, NextCognitiveAction, ScratchEntryKind

__all__ = [
    "CRITERION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "INTENT_PREFIX",
    "PAD_PREFIX",
    "SCHEMA_VERSION",
    "SCRATCH_PREFIX",
    "SEED_PREFIX",
    "SEPARATOR",
    "TARGET_PREFIX",
    "WORKSPACE_PREFIX",
    "canonical_criterion_id",
    "canonical_intent_id",
    "canonical_pad_id",
    "canonical_scratch_entry_id",
    "canonical_seed_id",
    "canonical_target_id",
    "canonical_workspace_id",
    "is_criterion_id",
    "is_intent_id",
    "is_pad_id",
    "is_scratch_entry_id",
    "is_seed_id",
    "is_target_id",
    "is_workspace_id",
]

INTENT_PREFIX = "intent_"
CRITERION_PREFIX = "criterion_"
TARGET_PREFIX = "target_"
WORKSPACE_PREFIX = "workspace_"
SEED_PREFIX = "seed_"
PAD_PREFIX = "pad_"
SCRATCH_PREFIX = "scratch_"
IDENTITY_HASH_LENGTH = 16
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_intent_id(iid: str | None) -> bool:
    return bool(iid) and isinstance(iid, str) and iid.startswith(INTENT_PREFIX)


def is_criterion_id(cid: str | None) -> bool:
    return bool(cid) and isinstance(cid, str) and cid.startswith(CRITERION_PREFIX)


def is_target_id(tid: str | None) -> bool:
    return bool(tid) and isinstance(tid, str) and tid.startswith(TARGET_PREFIX)


def is_workspace_id(wid: str | None) -> bool:
    return bool(wid) and isinstance(wid, str) and wid.startswith(WORKSPACE_PREFIX)


def is_seed_id(sid: str | None) -> bool:
    return bool(sid) and isinstance(sid, str) and sid.startswith(SEED_PREFIX)


def is_pad_id(pid: str | None) -> bool:
    return bool(pid) and isinstance(pid, str) and pid.startswith(PAD_PREFIX)


def is_scratch_entry_id(sid: str | None) -> bool:
    return bool(sid) and isinstance(sid, str) and sid.startswith(SCRATCH_PREFIX)


def canonical_pad_id(
    target_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic scratch pad id from owning target."""
    if not target_id or not str(target_id).strip():
        raise TargetIdentityError(
            "Target id is required for pad_id derivation."
        )
    payload = f"{target_id}{SEPARATOR}{schema_version}"
    return f"{PAD_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_scratch_entry_id(
    target_id: str,
    ordinal: int,
    kind: ScratchEntryKind,
    content: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic scratch entry id from target + ordinal + kind + content.

    The ordinal is the entry's position in the pad, which makes every entry
    uniquely reproducible. Identical observations at the same position
    collapse; the pad never duplicates an observation.
    """
    if not target_id or not str(target_id).strip():
        raise TargetIdentityError(
            "Target id is required for scratch entry id derivation."
        )
    if ordinal < 0:
        raise TargetIdentityError(
            f"Scratch entry ordinal must be >= 0, got {ordinal}."
        )
    if kind not in ScratchEntryKind:
        raise TargetIdentityError(
            f"Scratch entry kind is invalid for id derivation: {kind!r}."
        )
    if not content or not str(content).strip():
        raise TargetIdentityError(
            "Scratch entry content is required for id derivation."
        )
    payload = (
        f"{target_id}{SEPARATOR}{ordinal}{SEPARATOR}{kind.value}{SEPARATOR}"
        f"{content}{SEPARATOR}{schema_version}"
    )
    return f"{SCRATCH_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_intent_id(
    description: str,
    kind: IntentKind,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic intent id from description + kind."""
    normalized = str(description).lower().strip()
    if not normalized:
        raise TargetIdentityError(
            "Intent description is required for intent_id derivation."
        )
    if kind not in IntentKind:
        raise TargetIdentityError(
            f"Intent kind is invalid for intent_id derivation: {kind!r}."
        )
    payload = f"{normalized}{SEPARATOR}{kind.value}{SEPARATOR}{schema_version}"
    return f"{INTENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_criterion_id(
    target_id: str,
    description: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic criterion id from owning target + description."""
    if not target_id or not str(target_id).strip():
        raise TargetIdentityError(
            "Target id is required for criterion_id derivation."
        )
    normalized = str(description).lower().strip()
    if not normalized:
        raise TargetIdentityError(
            "Criterion description is required for criterion_id derivation."
        )
    payload = f"{target_id}{SEPARATOR}{normalized}{SEPARATOR}{schema_version}"
    return f"{CRITERION_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_target_id(
    intent_id: str,
    criterion_descriptions: tuple[str, ...],
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic target id from intent + sorted criterion descriptions.

    Identical targets collapse into one id, keeping the working set
    idempotent.

    Criterion descriptions must not contain the identity separator
    ``|``: the payload joins the descriptions with it, so a separator
    inside a description would make one criterion indistinguishable
    from several — two structurally different targets could collide
    into one id.  Derivation fails closed instead.
    """
    if not intent_id or not str(intent_id).strip():
        raise TargetIdentityError(
            "Intent id is required for target_id derivation."
        )
    if not criterion_descriptions:
        raise TargetIdentityError(
            "At least one criterion description is required for target_id derivation."
        )
    for description in criterion_descriptions:
        if SEPARATOR in description:
            raise TargetIdentityError(
                "Criterion description must not contain the identity "
                f"separator {SEPARATOR!r}: {description!r}."
            )
    payload = (
        f"{intent_id}{SEPARATOR}"
        + SEPARATOR.join(sorted(criterion_descriptions))
        + f"{SEPARATOR}{schema_version}"
    )
    return f"{TARGET_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_workspace_id(
    workspace_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic workspace id from workspace name."""
    normalized = str(workspace_name).lower().strip()
    if not normalized:
        raise TargetIdentityError(
            "Workspace name is required for workspace_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{WORKSPACE_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_seed_id(
    target_id: str,
    requested_operation: NextCognitiveAction,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic piggyback seed id from target + requested operation."""
    if not target_id or not str(target_id).strip():
        raise TargetIdentityError(
            "Target id is required for seed_id derivation."
        )
    if requested_operation not in NextCognitiveAction:
        raise TargetIdentityError(
            f"Requested operation is invalid for seed_id derivation: "
            f"{requested_operation!r}."
        )
    payload = (
        f"{target_id}{SEPARATOR}{requested_operation.value}{SEPARATOR}"
        f"{schema_version}"
    )
    return f"{SEED_PREFIX}{_truncate(_sha256_hex(payload))}"
