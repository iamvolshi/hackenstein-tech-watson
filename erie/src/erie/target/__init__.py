"""ERIE Target-Centered Cognition.

ERIE-002 — ERIE does not organize cognition around reasoning. ERIE organizes
cognition around Targets. Reasoning is one cognitive operation used to
advance a Target.

The enduring primitives: Intent (why cognition exists), Satisfaction
Criteria (what satisfaction means — without criteria, "Resolved" has no
meaning), TargetState (derived by evaluating criteria: unknown, partial,
ambiguous, resolved, exhausted, reopened), ActiveTargets (the persistent
working set: intent, criteria, derived state, pressure, next action, missing
evidence — persisting until satisfied, abandoned, or archived), Pressure
(independent of reasoning; decides between continuing deterministic
reasoning, waiting, seeking evidence, invoking semantic reasoning, or asking
the user), and the PiggybackSeed (the complete target state transferred to
semantic reasoning — the model never starts from scratch).

Deterministic cognition first. Model invocation is a policy decision, never
a default. Active targets wake only on relevant events — no continuous
background reasoning.

Architecture:
  - ``erie.target`` (this package) — target-centered cognition: deterministic
    state/pressure/action derivation, the active target working set, and the
    piggyback seed. Consumes nothing but its own models.
"""

from __future__ import annotations

from erie.target.exceptions import (
    TargetCompositionError,
    TargetError,
    TargetIdentityError,
)
from erie.target.identity import (
    CRITERION_PREFIX,
    IDENTITY_HASH_LENGTH,
    INTENT_PREFIX,
    PAD_PREFIX,
    SCHEMA_VERSION,
    SCRATCH_PREFIX,
    SEED_PREFIX,
    SEPARATOR,
    TARGET_PREFIX,
    WORKSPACE_PREFIX,
    canonical_criterion_id,
    canonical_intent_id,
    canonical_pad_id,
    canonical_scratch_entry_id,
    canonical_seed_id,
    canonical_target_id,
    canonical_workspace_id,
    is_criterion_id,
    is_intent_id,
    is_pad_id,
    is_scratch_entry_id,
    is_seed_id,
    is_target_id,
    is_workspace_id,
)
from erie.target.models import (
    ActiveTarget,
    CriterionEvaluation,
    CriterionKind,
    CriterionProvenance,
    CriterionStatus,
    EvaluationMethod,
    Intent,
    IntentKind,
    NextCognitiveAction,
    PiggybackSeed,
    SatisfactionCriterion,
    ScratchEntryKind,
    ScratchEntryStatus,
    ScratchPad,
    ScratchPadEntry,
    TargetLifecycle,
    TargetState,
    TargetWorkspace,
    TargetWorkspaceSummary,
    active_target_from_record,
    active_target_to_record,
)
from erie.target.scratch import (
    active_entries,
    discard_entry,
    discard_pad,
    mark_evaluated,
    scratch_note,
    verify_entry,
)
from erie.target.targets import (
    abandon_target,
    add_target,
    archive_target,
    create_criterion,
    create_intent,
    create_target,
    create_workspace,
    derive_state,
    derive_target,
    derive_target_summary,
    evaluate,
    next_action,
    pressure,
    seed_for_semantic_reasoning,
    targets_in,
    validate_workspace,
)

__all__ = [
    # Identity
    "INTENT_PREFIX",
    "CRITERION_PREFIX",
    "TARGET_PREFIX",
    "WORKSPACE_PREFIX",
    "SEED_PREFIX",
    "PAD_PREFIX",
    "SCRATCH_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "canonical_intent_id",
    "canonical_criterion_id",
    "canonical_target_id",
    "canonical_workspace_id",
    "canonical_seed_id",
    "is_intent_id",
    "is_criterion_id",
    "is_target_id",
    "is_workspace_id",
    "is_seed_id",
    # Models
    "Intent",
    "IntentKind",
    "SatisfactionCriterion",
    "CriterionKind",
    "EvaluationMethod",
    "CriterionProvenance",
    "CriterionEvaluation",
    "CriterionStatus",
    "ActiveTarget",
    "active_target_from_record",
    "active_target_to_record",
    "TargetState",
    "TargetLifecycle",
    "NextCognitiveAction",
    "TargetWorkspace",
    "TargetWorkspaceSummary",
    "PiggybackSeed",
    "ScratchPad",
    "ScratchPadEntry",
    "ScratchEntryKind",
    "ScratchEntryStatus",
    # Cognition
    "create_intent",
    "create_criterion",
    "create_target",
    "derive_target",
    "create_workspace",
    "add_target",
    "evaluate",
    "derive_state",
    "pressure",
    "next_action",
    "targets_in",
    "derive_target_summary",
    "validate_workspace",
    "abandon_target",
    "archive_target",
    "seed_for_semantic_reasoning",
    # Scratch pad
    "scratch_note",
    "mark_evaluated",
    "discard_entry",
    "verify_entry",
    "active_entries",
    "discard_pad",
    "canonical_pad_id",
    "canonical_scratch_entry_id",
    "is_pad_id",
    "is_scratch_entry_id",
    # Exceptions
    "TargetError",
    "TargetIdentityError",
    "TargetCompositionError",
]
