"""Deterministic strategy identity.

ERIE-authoritative identity strategy — the strategy_id is derived from the
investigation id + schema version, not from execution state.

  strategy_id = "strategy_" + sha256(investigation_id + "|" + schema_version)[:16]

Candidate ids are derived from plan ids:

  candidate_id = "candidate_" + sha256(plan_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)
from erie.strategy.exceptions import StrategyIdentityError
from erie.strategy.models import StrategyIdentity

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "STRATEGY_PREFIX",
    "CANDIDATE_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_strategy_id",
    "canonical_candidate_id",
    "strategy_identity",
    "is_strategy_id",
    "normalize_investigation_id",
    "normalize_plan_id",
    "StrategyIdentity",
    "Investigation",
    "CanonicalInvestigation",
]

IDENTITY_HASH_LENGTH = 16
STRATEGY_PREFIX = "strategy_"
CANDIDATE_PREFIX = "candidate_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_strategy_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a strategy id (``strategy_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(STRATEGY_PREFIX)


def normalize_investigation_id(iid: str | None) -> str:
    """Normalize an investigation id for identity derivation."""
    if not iid:
        return ""
    return str(iid).lower().strip()


def normalize_plan_id(pid: str | None) -> str:
    """Normalize a plan id for identity derivation."""
    if not pid:
        return ""
    return str(pid).lower().strip()


def canonical_strategy_id(
    investigation_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic strategy id from investigation id + schema version."""
    normalized = normalize_investigation_id(investigation_id)
    if not normalized:
        raise StrategyIdentityError(
            "Investigation id is required for strategy_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{STRATEGY_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_candidate_id(
    plan_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic candidate id from plan id + schema version."""
    normalized = normalize_plan_id(plan_id)
    if not normalized:
        raise StrategyIdentityError(
            "Plan id is required for candidate_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{CANDIDATE_PREFIX}{_truncate(_sha256_hex(payload))}"


def strategy_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> StrategyIdentity:
    """Compute the deterministic identity bundle for a strategy.

    Returns a :class:`StrategyIdentity` bundling the ``strategy_id`` and the
    investigation ids.
    """
    normalized = normalize_investigation_id(investigation.investigation_id)
    if not normalized:
        raise StrategyIdentityError(
            "Investigation id is required for strategy identity."
        )
    return StrategyIdentity(
        strategy_id=canonical_strategy_id(
            investigation.investigation_id, schema_version=schema_version
        ),
        investigation_id=normalized,
        investigation_canonical_id=investigation.canonical_id,
        schema_version=schema_version,
    )
