"""Deterministic identity for retrieval planning artifacts.

All IDs are derived from stable inputs via sha256, matching the pattern in
``erie.target.identity``.  Identical inputs always yield identical IDs — the
plan is idempotent and reproducible.
"""

from __future__ import annotations

from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)
from erie.target.exceptions import TargetIdentityError
from erie.target.identity import (
    SCHEMA_VERSION,
    SEPARATOR,
)

PLAN_PREFIX = "rplan_"
STEP_PREFIX = "rstep_"
NEED_PREFIX = "rneed_"
CANDIDATE_PREFIX = "rcand_"
RUN_PREFIX = "rrun_"
BINDING_PREFIX = "rbind_"
SUFFICIENCY_PREFIX = "rsuff_"
REPORT_PREFIX = "rsrpt_"
UNDERSTANDING_PREFIX = "runder_"
RSEED_PREFIX = "rseed_"
ARPKT_PREFIX = "arpkt_"
ARING_PREFIX = "aring_"
ARBLK_PREFIX = "arblk_"
SADFT_PREFIX = "sadft_"
SAFRG_PREFIX = "safrg_"
SAREA_PREFIX = "sarea_"
RANS_PREFIX = "rans_"
ATEXP_PREFIX = "atexp_"

__all__ = [
    "ARBLK_PREFIX",
    "ARING_PREFIX",
    "ARPKT_PREFIX",
    "BINDING_PREFIX",
    "CANDIDATE_PREFIX",
    "NEED_PREFIX",
    "PLAN_PREFIX",
    "REPORT_PREFIX",
    "RSEED_PREFIX",
    "RUN_PREFIX",
    "RANS_PREFIX",
    "ATEXP_PREFIX",
    "SADFT_PREFIX",
    "SAREA_PREFIX",
    "SAFRG_PREFIX",
    "STEP_PREFIX",
    "SUFFICIENCY_PREFIX",
    "UNDERSTANDING_PREFIX",
    "canonical_binding_id",
    "canonical_candidate_id",
    "canonical_need_id",
    "canonical_packet_id",
    "canonical_plan_id",
    "canonical_report_id",
    "canonical_retrieval_seed_id",
    "canonical_run_id",
    "canonical_step_id",
    "canonical_sufficiency_id",
    "canonical_understanding_id",
    "canonical_ingredient_id",
    "canonical_blocker_id",
    "canonical_draft_id",
    "canonical_fragment_id",
    "canonical_reason_id",
    "canonical_rendered_answer_id",
    "canonical_answer_trace_export_id",
]


def canonical_plan_id(
    target_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic plan id from the owning target."""
    if not target_id or not str(target_id).strip():
        raise TargetIdentityError(
            "Target id is required for plan_id derivation."
        )
    payload = f"{target_id}{SEPARATOR}{schema_version}"
    return f"{PLAN_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_need_id(
    criterion_ids: tuple[str, ...],
    mode: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic need id from the criterion ids it serves and the mode."""
    if not criterion_ids:
        raise TargetIdentityError(
            "At least one criterion_id is required for need_id derivation."
        )
    payload = SEPARATOR.join(sorted(criterion_ids) + [mode, str(schema_version)])
    return f"{NEED_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_step_id(
    need_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic step id from the need it fulfils."""
    if not need_id or not str(need_id).strip():
        raise TargetIdentityError(
            "Need id is required for step_id derivation."
        )
    payload = f"{need_id}{SEPARATOR}{schema_version}"
    return f"{STEP_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_candidate_id(
    step_id: str,
    source_reference: str,
    content_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic candidate id from step + source + content.

    The payload joins step, source, and content with the identity
    separator ``|``.  ``step_id`` is an engine id and ``source_reference``
    is free text, so neither may contain the separator; a separator
    inside the source would make two different (source, content) pairs
    produce one id.  ``content_reference`` may contain the separator —
    the established evidence-id format (``source|location|acquired_at``)
    does — and with a separator-free step and source the payload still
    parses uniquely.  Derivation fails closed on a separator in the
    source instead of silently colliding.
    """
    if not step_id or not str(step_id).strip():
        raise TargetIdentityError(
            "Step id is required for candidate_id derivation."
        )
    if not source_reference or not str(source_reference).strip():
        raise TargetIdentityError(
            "Source reference is required for candidate_id derivation."
        )
    if not content_reference or not str(content_reference).strip():
        raise TargetIdentityError(
            "Content reference is required for candidate_id derivation."
        )
    if SEPARATOR in source_reference:
        raise TargetIdentityError(
            "Source reference must not contain the identity separator "
            f"{SEPARATOR!r}: {source_reference!r}."
        )
    payload = SEPARATOR.join(
        [step_id, source_reference, content_reference, str(schema_version)]
    )
    return f"{CANDIDATE_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_run_id(
    plan_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic run id from the owning plan."""
    if not plan_id or not str(plan_id).strip():
        raise TargetIdentityError(
            "Plan id is required for run_id derivation."
        )
    payload = f"{plan_id}{SEPARATOR}{schema_version}"
    return f"{RUN_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_binding_id(
    candidate_id: str,
    criterion_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic binding id from candidate + criterion."""
    if not candidate_id or not str(candidate_id).strip():
        raise TargetIdentityError(
            "Candidate id is required for binding_id derivation."
        )
    if not criterion_id or not str(criterion_id).strip():
        raise TargetIdentityError(
            "Criterion id is required for binding_id derivation."
        )
    payload = SEPARATOR.join(
        [candidate_id, criterion_id, str(schema_version)]
    )
    return f"{BINDING_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_sufficiency_id(
    criterion_id: str,
    state: str,
    candidate_ids: tuple[str, ...],
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic sufficiency id from criterion + state + candidates."""
    if not criterion_id or not str(criterion_id).strip():
        raise TargetIdentityError(
            "Criterion id is required for sufficiency_id derivation."
        )
    if not state or not str(state).strip():
        raise TargetIdentityError(
            "State is required for sufficiency_id derivation."
        )
    sorted_candidates = sorted(candidate_ids)
    parts = [criterion_id, state, *sorted_candidates, str(schema_version)]
    payload = SEPARATOR.join(parts)
    return f"{SUFFICIENCY_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_report_id(
    plan_id: str,
    run_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic report id from plan + run."""
    if not plan_id or not str(plan_id).strip():
        raise TargetIdentityError(
            "Plan id is required for report_id derivation."
        )
    if not run_id or not str(run_id).strip():
        raise TargetIdentityError(
            "Run id is required for report_id derivation."
        )
    payload = SEPARATOR.join([plan_id, run_id, str(schema_version)])
    return f"{REPORT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_understanding_id(
    sufficiency_report_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic understanding report id from the sufficiency report id."""
    if not sufficiency_report_id or not str(sufficiency_report_id).strip():
        raise TargetIdentityError(
            "Sufficiency report id is required for understanding report id."
        )
    payload = f"{sufficiency_report_id}{SEPARATOR}{schema_version}"
    return f"{UNDERSTANDING_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_retrieval_seed_id(
    understanding_report_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic retrieval understanding seed id from understanding report id."""
    if not understanding_report_id or not str(understanding_report_id).strip():
        raise TargetIdentityError(
            "Understanding report id is required for seed_id derivation."
        )
    payload = f"{understanding_report_id}{SEPARATOR}{schema_version}"
    return f"{RSEED_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_packet_id(
    seed_id: str,
    readiness_state: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic answer readiness packet id from seed + readiness state."""
    if not seed_id or not str(seed_id).strip():
        raise TargetIdentityError(
            "Seed id is required for packet_id derivation."
        )
    if not readiness_state or not str(readiness_state).strip():
        raise TargetIdentityError(
            "Readiness state is required for packet_id derivation."
        )
    payload = SEPARATOR.join(
        [seed_id, readiness_state, str(schema_version)]
    )
    return f"{ARPKT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_ingredient_id(
    criterion_id: str,
    seed_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic answer ingredient id from criterion + seed."""
    if not criterion_id or not str(criterion_id).strip():
        raise TargetIdentityError(
            "Criterion id is required for ingredient_id derivation."
        )
    if not seed_id or not str(seed_id).strip():
        raise TargetIdentityError(
            "Seed id is required for ingredient_id derivation."
        )
    payload = SEPARATOR.join(
        [criterion_id, seed_id, str(schema_version)]
    )
    return f"{ARING_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_blocker_id(
    blocker_state: str,
    seed_id: str,
    affected_criterion_ids: tuple[str, ...],
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic answer blocker id from state + seed + affected criteria."""
    if not blocker_state or not str(blocker_state).strip():
        raise TargetIdentityError(
            "Blocker state is required for blocker_id derivation."
        )
    if not seed_id or not str(seed_id).strip():
        raise TargetIdentityError(
            "Seed id is required for blocker_id derivation."
        )
    sorted_criteria = sorted(affected_criterion_ids)
    payload = SEPARATOR.join(
        [blocker_state, seed_id, *sorted_criteria, str(schema_version)]
    )
    return f"{ARBLK_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_draft_id(
    packet_id: str,
    draft_state: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic supported answer draft id from packet + draft state."""
    if not packet_id or not str(packet_id).strip():
        raise TargetIdentityError(
            "Packet id is required for draft_id derivation."
        )
    if not draft_state or not str(draft_state).strip():
        raise TargetIdentityError(
            "Draft state is required for draft_id derivation."
        )
    payload = SEPARATOR.join([packet_id, draft_state, str(schema_version)])
    return f"{SADFT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_fragment_id(
    ingredient_id: str,
    packet_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic supported answer fragment id from ingredient + packet."""
    if not ingredient_id or not str(ingredient_id).strip():
        raise TargetIdentityError(
            "Ingredient id is required for fragment_id derivation."
        )
    if not packet_id or not str(packet_id).strip():
        raise TargetIdentityError(
            "Packet id is required for fragment_id derivation."
        )
    payload = SEPARATOR.join(
        [ingredient_id, packet_id, str(schema_version)]
    )
    return f"{SAFRG_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_reason_id(
    blocker_id: str,
    packet_id: str,
    draft_state: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic cannot-answer reason id from blocker + packet + state."""
    if not blocker_id or not str(blocker_id).strip():
        raise TargetIdentityError(
            "Blocker id is required for reason_id derivation."
        )
    if not packet_id or not str(packet_id).strip():
        raise TargetIdentityError(
            "Packet id is required for reason_id derivation."
        )
    if not draft_state or not str(draft_state).strip():
        raise TargetIdentityError(
            "Draft state is required for reason_id derivation."
        )
    payload = SEPARATOR.join(
        [blocker_id, packet_id, draft_state, str(schema_version)]
    )
    return f"{SAREA_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_rendered_answer_id(
    draft_id: str,
    answer_state: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic rendered answer id from draft id + answer state."""
    if not draft_id or not str(draft_id).strip():
        raise TargetIdentityError(
            "Draft id is required for rendered_answer_id derivation."
        )
    if not answer_state or not str(answer_state).strip():
        raise TargetIdentityError(
            "Answer state is required for rendered_answer_id derivation."
        )
    payload = SEPARATOR.join([draft_id, answer_state, str(schema_version)])
    return f"{RANS_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_answer_trace_export_id(
    answer_id: str,
    export_state: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic answer trace export id from answer id + export state."""
    if not answer_id or not str(answer_id).strip():
        raise TargetIdentityError(
            "Answer id is required for answer_trace_export_id derivation."
        )
    if not export_state or not str(export_state).strip():
        raise TargetIdentityError(
            "Export state is required for answer_trace_export_id derivation."
        )
    payload = SEPARATOR.join([answer_id, export_state, str(schema_version)])
    return f"{ATEXP_PREFIX}{_truncate(_sha256_hex(payload))}"
