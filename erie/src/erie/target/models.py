"""Target-centered cognition models.

ERIE-002 — ERIE does not organize cognition around reasoning. It organizes
cognition around Targets. Reasoning is one cognitive operation used to
advance a Target.

The enduring primitives:

- **Intent** — why cognition exists.
- **Satisfaction Criteria** — what it means for a Target to be satisfied.
  Without criteria, "Resolved" has no meaning.
- **ActiveTarget** — the persistent object of cognition: intent, criteria,
  evaluations, derived state, pressure, next action, and missing evidence.
  It persists until satisfied, abandoned, or archived.
- **TargetState** — derived by evaluating the criteria. These are
  evaluations, never goals.
- **PiggybackSeed** — the complete Target state transferred when semantic
  reasoning is invoked. The model never starts from scratch; it joins an
  already active investigation.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Nothing here guesses, hallucinates, or invents evidence.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class IntentKind(StrEnum):
    """Why cognition exists — the intent vocabulary."""

    INVESTIGATE = "investigate"
    RESOLVE = "resolve"
    VERIFY = "verify"
    EXPLAIN = "explain"
    TRACK = "track"


class CriterionStatus(StrEnum):
    """The evaluated status of a single satisfaction criterion.

    Statuses are deterministic evaluations of available knowledge — never
    guesses.
    """

    UNSATISFIED = "unsatisfied"
    SATISFIED = "satisfied"
    AMBIGUOUS = "ambiguous"
    EXHAUSTED = "exhausted"


class TargetState(StrEnum):
    """The derived state of a target.

    State is an evaluation of the target's criteria — never a goal. States
    are not lifecycle states; the lifecycle (active/satisfied/abandoned/
    archived) is tracked separately.
    """

    UNKNOWN = "unknown"
    PARTIAL = "partial"
    AMBIGUOUS = "ambiguous"
    RESOLVED = "resolved"
    EXHAUSTED = "exhausted"
    REOPENED = "reopened"


class TargetLifecycle(StrEnum):
    """The persistent lifecycle of an active target.

    Active targets persist until satisfied, abandoned, or archived. Terminal
    states are never regressed.
    """

    ACTIVE = "active"
    SATISFIED = "satisfied"
    ABANDONED = "abandoned"
    ARCHIVED = "archived"


class NextCognitiveAction(StrEnum):
    """The deterministic next cognitive action for a target.

    Chosen by policy from the derived state and pressure. Model invocation is
    a policy decision, never a default behavior.
    """

    CONTINUE = "continue"
    WAIT = "wait"
    ACQUIRE_EVIDENCE = "acquire_evidence"
    ASK = "ask"
    INVOKE_SEMANTIC_REASONING = "invoke_semantic_reasoning"
    RESOLVE = "resolve"


class CriterionKind(StrEnum):
    """The criterion ontology — what kinds of satisfaction criteria exist.

    Not implementations: kinds are the architectural vocabulary. Criteria
    are evaluated by their declared ``evaluation_method``.
    """

    UNSPECIFIED = "unspecified"
    EVIDENCE = "evidence"
    IDENTITY = "identity"
    TEMPORAL = "temporal"
    CONSISTENCY = "consistency"
    COMPLETENESS = "completeness"
    CONSTRAINT = "constraint"


class EvaluationMethod(StrEnum):
    """How a criterion is evaluated — the deterministic method contract.

    The method is declared on the criterion; evaluation itself remains a
    deterministic operation.
    """

    UNSPECIFIED = "unspecified"
    EVIDENCE = "evidence"
    CHRONOS_STATE = "chronos_state"
    TEMPORAL = "temporal"
    CONSTRAINT = "constraint"
    EXTERNAL = "external"
    DERIVED = "derived"


class CriterionProvenance(StrEnum):
    """Where a criterion came from — full traceability."""

    USER = "user"
    TEMPLATE = "template"
    DERIVED = "derived"
    INVESTIGATION = "investigation"


class ScratchEntryKind(StrEnum):
    """What belongs in the cognitive scratch pad.

    The pad holds what is currently being considered — working cognition,
    never knowledge. These kinds are the vocabulary of temporary thought.
    """

    OBSERVATION = "observation"
    POSSIBLE_EXPLANATION = "possible_explanation"
    CANDIDATE_PATH = "candidate_path"
    ELIMINATED_POSSIBILITY = "eliminated_possibility"
    WORKING_NOTE = "working_note"
    REMINDER = "reminder"
    INTERMEDIATE_DERIVATION = "intermediate_derivation"
    UNRESOLVED_CONTRADICTION = "unresolved_contradiction"
    BREADCRUMB = "breadcrumb"
    SEMANTIC_NOTE = "semantic_note"


class ScratchEntryStatus(StrEnum):
    """The lifecycle of a scratch pad entry.

    Observation -> evaluated -> discarded, or verified (a validated outcome
    candidate). Nothing moves directly from speculation into persistent
    knowledge; everything must pass deterministic validation. Discarded and
    verified entries are terminal.
    """

    CURRENT = "current"
    EVALUATED = "evaluated"
    DISCARDED = "discarded"
    VERIFIED = "verified"


@dataclass(frozen=True)
class Intent:
    """Why cognition exists.

    ``intent_id`` is deterministic from description + kind — identical
    intents collapse into one.
    """

    intent_id: str
    description: str
    kind: IntentKind = IntentKind.INVESTIGATE
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.intent_id or not str(self.intent_id).strip():
            raise ValueError("Intent.intent_id is required.")
        if not self.description or not str(self.description).strip():
            raise ValueError("Intent.description is required.")
        if not isinstance(self.kind, IntentKind):
            raise ValueError(f"Intent.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class SatisfactionCriterion:
    """A first-class satisfaction criterion.

    What it means for a target to be satisfied — now a deterministic object,
    not just text:

    - ``kind`` — the criterion ontology (evidence, identity, temporal,
      consistency, completeness, constraint)
    - ``required`` — the criterion must be satisfied for resolution
    - ``blocking`` — an unsatisfied blocking criterion forces escalation and
      prevents resolution (blocking implies required)
    - ``alternative_group`` — criteria sharing a group form an OR clause:
      the group is satisfied when any member is satisfied; groups AND with
      everything else
    - ``weight`` — deterministic influence on target pressure
    - ``derived_from`` — the criterion this one was derived from (recursive
      cognition)
    - ``evaluation_method`` — the declared deterministic evaluation contract
    - ``provenance`` — where the criterion came from, fully traceable

    The criterion's status lives in the target's evaluations; this object is
    the definition.
    """

    criterion_id: str
    target_id: str
    description: str
    kind: CriterionKind = CriterionKind.UNSPECIFIED
    required: bool = True
    blocking: bool = False
    alternative_group: str = ""
    weight: int = 0
    derived_from: str = ""
    evaluation_method: EvaluationMethod = EvaluationMethod.UNSPECIFIED
    provenance: CriterionProvenance = CriterionProvenance.USER
    provenance_reference: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.criterion_id or not str(self.criterion_id).strip():
            raise ValueError("SatisfactionCriterion.criterion_id is required.")
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("SatisfactionCriterion.target_id is required.")
        if not self.description or not str(self.description).strip():
            raise ValueError("SatisfactionCriterion.description is required.")
        if not isinstance(self.kind, CriterionKind):
            raise ValueError(f"SatisfactionCriterion.kind is invalid: {self.kind!r}.")
        if self.blocking and not self.required:
            raise ValueError(
                "A blocking criterion must also be required."
            )
        if self.weight < 0:
            raise ValueError(
                f"SatisfactionCriterion.weight must be >= 0, got {self.weight}."
            )
        if self.derived_from and not self.derived_from.startswith("criterion_"):
            raise ValueError(
                "derived_from must reference a 'criterion_' id."
            )
        if not isinstance(self.evaluation_method, EvaluationMethod):
            raise ValueError(
                f"SatisfactionCriterion.evaluation_method is invalid: "
                f"{self.evaluation_method!r}."
            )
        if not isinstance(self.provenance, CriterionProvenance):
            raise ValueError(
                f"SatisfactionCriterion.provenance is invalid: "
                f"{self.provenance!r}."
            )


@dataclass(frozen=True)
class CriterionEvaluation:
    """The deterministic evaluation of one criterion at a point in time.

    ``missing_evidence`` names what evidence would resolve the criterion;
    ``evidence_references`` cites what supports the current status.
    """

    criterion_id: str
    status: CriterionStatus
    evidence_references: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()
    description: str = ""

    def __post_init__(self) -> None:
        if not self.criterion_id or not str(self.criterion_id).strip():
            raise ValueError("CriterionEvaluation.criterion_id is required.")
        if not isinstance(self.status, CriterionStatus):
            raise ValueError(
                f"CriterionEvaluation.status is invalid: {self.status!r}."
            )


@dataclass(frozen=True)
class ScratchPadEntry:
    """A single entry in a target's cognitive scratch pad.

    Disposable, editable, expected to change. It is not knowledge, not truth,
    and not persistent memory — it is what is currently being considered.
    """

    entry_id: str
    target_id: str
    kind: ScratchEntryKind
    content: str
    status: ScratchEntryStatus = ScratchEntryStatus.CURRENT
    provenance: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.entry_id or not str(self.entry_id).strip():
            raise ValueError("ScratchPadEntry.entry_id is required.")
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("ScratchPadEntry.target_id is required.")
        if not isinstance(self.kind, ScratchEntryKind):
            raise ValueError(f"ScratchPadEntry.kind is invalid: {self.kind!r}.")
        if not self.content or not str(self.content).strip():
            raise ValueError("ScratchPadEntry.content is required.")
        if not isinstance(self.status, ScratchEntryStatus):
            raise ValueError(f"ScratchPadEntry.status is invalid: {self.status!r}.")


@dataclass(frozen=True)
class ScratchPad:
    """A target's temporary cognitive workspace.

    Exists solely to support the active investigation. The pad is not
    knowledge, not truth, not persistent memory, and never the source of
    truth: identity, evidence, relationships, events, and persistent
    conclusions belong in Chronos. Only validated outcomes become knowledge.
    """

    pad_id: str
    target_id: str
    entries: tuple[ScratchPadEntry, ...] = ()
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.pad_id or not str(self.pad_id).strip():
            raise ValueError("ScratchPad.pad_id is required.")
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("ScratchPad.target_id is required.")


@dataclass(frozen=True)
class ActiveTarget:
    """The persistent object of cognition.

    Carries its intent, satisfaction criteria, latest evaluations, the
    derived state, lifecycle, pressure, next cognitive action, and missing
    evidence. State, pressure, and next action are derived — they are never
    set by hand.
    """

    target_id: str
    intent: Intent
    criteria: tuple[SatisfactionCriterion, ...] = ()
    evaluations: tuple[CriterionEvaluation, ...] = ()
    scratch_pad: ScratchPad | None = None
    state: TargetState = TargetState.UNKNOWN
    lifecycle: TargetLifecycle = TargetLifecycle.ACTIVE
    pressure: int = 0
    next_action: NextCognitiveAction = NextCognitiveAction.WAIT
    missing_evidence: tuple[str, ...] = ()
    was_resolved: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("ActiveTarget.target_id is required.")
        if not self.criteria:
            raise ValueError("ActiveTarget.criteria must not be empty.")
        if self.scratch_pad is not None and self.scratch_pad.target_id != self.target_id:
            raise ValueError(
                "ActiveTarget.scratch_pad must belong to this target."
            )
        if self.pressure < 0 or self.pressure > 9:
            raise ValueError(
                f"ActiveTarget.pressure must be in [0, 9], got {self.pressure}."
            )
        if not isinstance(self.state, TargetState):
            raise ValueError(f"ActiveTarget.state is invalid: {self.state!r}.")
        if not isinstance(self.lifecycle, TargetLifecycle):
            raise ValueError(
                f"ActiveTarget.lifecycle is invalid: {self.lifecycle!r}."
            )
        if not isinstance(self.next_action, NextCognitiveAction):
            raise ValueError(
                f"ActiveTarget.next_action is invalid: {self.next_action!r}."
            )

    def __str__(self) -> str:
        return self.target_id


@dataclass(frozen=True)
class TargetWorkspaceSummary:
    """Immutable, derived summary of a target workspace."""

    workspace_id: str = ""
    total_targets: int = 0
    active_targets: int = 0
    satisfied_targets: int = 0
    abandoned_targets: int = 0
    archived_targets: int = 0
    resolved_targets: int = 0
    unresolved_targets: int = 0
    state_distribution: tuple[tuple[TargetState, int], ...] = ()
    lifecycle_distribution: tuple[tuple[TargetLifecycle, int], ...] = ()

    def __post_init__(self) -> None:
        for name in (
            "total_targets",
            "active_targets",
            "satisfied_targets",
            "abandoned_targets",
            "archived_targets",
            "resolved_targets",
            "unresolved_targets",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"TargetWorkspaceSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class TargetWorkspace:
    """The working set of active targets.

    ERIE maintains this set; targets persist until satisfied, abandoned, or
    archived. The workspace owns nothing but its targets.
    """

    workspace_id: str
    workspace_name: str
    targets: tuple[ActiveTarget, ...] = ()
    summary: TargetWorkspaceSummary = field(default_factory=TargetWorkspaceSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.workspace_id or not str(self.workspace_id).strip():
            raise ValueError("TargetWorkspace.workspace_id is required.")
        if not self.workspace_name or not str(self.workspace_name).strip():
            raise ValueError("TargetWorkspace.workspace_name is required.")

    def __str__(self) -> str:
        return self.workspace_name


@dataclass(frozen=True)
class PiggybackSeed:
    """The complete target state transferred to semantic reasoning.

    When semantic reasoning is invoked, the model receives everything — the
    target, its criteria, the derived state, satisfied and unsatisfied
    criteria, missing evidence, pressure, and the requested cognitive
    operation. The model never starts from scratch; it joins an already
    active investigation.
    """

    seed_id: str
    target_id: str
    intent: Intent
    criteria: tuple[SatisfactionCriterion, ...] = ()
    evaluations: tuple[CriterionEvaluation, ...] = ()
    scratch_pad: ScratchPad | None = None
    state: TargetState = TargetState.UNKNOWN
    satisfied_criteria: tuple[str, ...] = ()
    unsatisfied_criteria: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()
    pressure: int = 0
    requested_operation: NextCognitiveAction = NextCognitiveAction.WAIT
    description: str = ""
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.seed_id or not str(self.seed_id).strip():
            raise ValueError("PiggybackSeed.seed_id is required.")
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("PiggybackSeed.target_id is required.")
        if self.pressure < 0 or self.pressure > 9:
            raise ValueError(
                f"PiggybackSeed.pressure must be in [0, 9], got {self.pressure}."
            )
        if not isinstance(self.state, TargetState):
            raise ValueError(f"PiggybackSeed.state is invalid: {self.state!r}.")
        if not isinstance(self.requested_operation, NextCognitiveAction):
            raise ValueError(
                f"PiggybackSeed.requested_operation is invalid: "
                f"{self.requested_operation!r}."
            )


# ─── serialization ──────────────────────────────────────────────────────────
# Explicit record conversion — the boundary established by
# ``erie.docket.serialization`` and the ``erie.target.retrieval`` record
# functions: tuples become lists, enums become their values, and
# ``metadata`` is carried verbatim (the record layer that persists an
# execution encodes values that are not JSON-native — see
# :mod:`erie.application.persistence`).  Rebuilds go through each model's
# own bounds checks, so a malformed or forged record fails clearly instead
# of entering the system.


def _record_str(record: Mapping[str, object], name: str) -> str:
    value = record.get(name)
    if not isinstance(value, str):
        raise ValueError(f"target record {name} must be a string.")
    return value


def _record_int(record: Mapping[str, object], name: str) -> int:
    value = record.get(name)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"target record {name} must be an integer.")
    return value


def _record_bool(record: Mapping[str, object], name: str) -> bool:
    value = record.get(name)
    if not isinstance(value, bool):
        raise ValueError(f"target record {name} must be a boolean.")
    return value


def _record_str_list(record: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"target record {name} must be a list of strings.")
    return tuple(value)


def _record_metadata(record: Mapping[str, object]) -> dict[str, Any]:
    value = record.get("metadata")
    if not isinstance(value, dict):
        raise ValueError("target record metadata must be an object.")
    return deepcopy(value)


def _intent_to_record(intent: Intent) -> dict[str, object]:
    return {
        "intent_id": intent.intent_id,
        "description": intent.description,
        "kind": intent.kind.value,
        "schema_version": intent.schema_version,
    }


def _intent_from_record(record: object) -> Intent:
    if not isinstance(record, Mapping):
        raise ValueError("target record intent must be an object.")
    return Intent(
        intent_id=_record_str(record, "intent_id"),
        description=_record_str(record, "description"),
        kind=IntentKind(_record_str(record, "kind")),
        schema_version=_record_int(record, "schema_version"),
    )


def _criterion_to_record(criterion: SatisfactionCriterion) -> dict[str, object]:
    return {
        "criterion_id": criterion.criterion_id,
        "target_id": criterion.target_id,
        "description": criterion.description,
        "kind": criterion.kind.value,
        "required": criterion.required,
        "blocking": criterion.blocking,
        "alternative_group": criterion.alternative_group,
        "weight": criterion.weight,
        "derived_from": criterion.derived_from,
        "evaluation_method": criterion.evaluation_method.value,
        "provenance": criterion.provenance.value,
        "provenance_reference": criterion.provenance_reference,
        "schema_version": criterion.schema_version,
    }


def _criterion_from_record(record: object) -> SatisfactionCriterion:
    if not isinstance(record, Mapping):
        raise ValueError("target record criterion must be an object.")
    return SatisfactionCriterion(
        criterion_id=_record_str(record, "criterion_id"),
        target_id=_record_str(record, "target_id"),
        description=_record_str(record, "description"),
        kind=CriterionKind(_record_str(record, "kind")),
        required=_record_bool(record, "required"),
        blocking=_record_bool(record, "blocking"),
        alternative_group=_record_str(record, "alternative_group"),
        weight=_record_int(record, "weight"),
        derived_from=_record_str(record, "derived_from"),
        evaluation_method=EvaluationMethod(
            _record_str(record, "evaluation_method")
        ),
        provenance=CriterionProvenance(_record_str(record, "provenance")),
        provenance_reference=_record_str(record, "provenance_reference"),
        schema_version=_record_int(record, "schema_version"),
    )


def _evaluation_to_record(evaluation: CriterionEvaluation) -> dict[str, object]:
    return {
        "criterion_id": evaluation.criterion_id,
        "status": evaluation.status.value,
        "evidence_references": list(evaluation.evidence_references),
        "missing_evidence": list(evaluation.missing_evidence),
        "description": evaluation.description,
    }


def _evaluation_from_record(record: object) -> CriterionEvaluation:
    if not isinstance(record, Mapping):
        raise ValueError("target record evaluation must be an object.")
    return CriterionEvaluation(
        criterion_id=_record_str(record, "criterion_id"),
        status=CriterionStatus(_record_str(record, "status")),
        evidence_references=_record_str_list(record, "evidence_references"),
        missing_evidence=_record_str_list(record, "missing_evidence"),
        description=_record_str(record, "description"),
    )


def _scratch_pad_to_record(pad: ScratchPad) -> dict[str, object]:
    return {
        "pad_id": pad.pad_id,
        "target_id": pad.target_id,
        "entries": [
            {
                "entry_id": entry.entry_id,
                "target_id": entry.target_id,
                "kind": entry.kind.value,
                "content": entry.content,
                "status": entry.status.value,
                "provenance": entry.provenance,
                "schema_version": entry.schema_version,
            }
            for entry in pad.entries
        ],
        "schema_version": pad.schema_version,
    }


def _scratch_pad_from_record(record: object) -> ScratchPad:
    if not isinstance(record, Mapping):
        raise ValueError("target record scratch_pad must be an object.")
    entries_raw = record.get("entries")
    if not isinstance(entries_raw, list):
        raise ValueError("target record scratch_pad entries must be a list.")
    entries: list[ScratchPadEntry] = []
    for item in entries_raw:
        if not isinstance(item, Mapping):
            raise ValueError("target record scratch pad entry must be an object.")
        entries.append(
            ScratchPadEntry(
                entry_id=_record_str(item, "entry_id"),
                target_id=_record_str(item, "target_id"),
                kind=ScratchEntryKind(_record_str(item, "kind")),
                content=_record_str(item, "content"),
                status=ScratchEntryStatus(_record_str(item, "status")),
                provenance=_record_str(item, "provenance"),
                schema_version=_record_int(item, "schema_version"),
            )
        )
    return ScratchPad(
        pad_id=_record_str(record, "pad_id"),
        target_id=_record_str(record, "target_id"),
        entries=tuple(entries),
        schema_version=_record_int(record, "schema_version"),
    )


def active_target_to_record(target: ActiveTarget) -> dict[str, Any]:
    """Serialize an :class:`ActiveTarget` into a deterministic record.

    Structural conversion only: the target is written exactly as held —
    intent, criteria, evaluations, scratch pad, derived state, lifecycle,
    pressure, next action, and metadata — so a rebuild reproduces the same
    object with the same identities.
    """
    if not isinstance(target, ActiveTarget):
        raise ValueError("active_target_to_record requires an ActiveTarget.")
    return {
        "target_id": target.target_id,
        "intent": _intent_to_record(target.intent),
        "criteria": [_criterion_to_record(c) for c in target.criteria],
        "evaluations": [_evaluation_to_record(e) for e in target.evaluations],
        "scratch_pad": (
            None
            if target.scratch_pad is None
            else _scratch_pad_to_record(target.scratch_pad)
        ),
        "state": target.state.value,
        "lifecycle": target.lifecycle.value,
        "pressure": target.pressure,
        "next_action": target.next_action.value,
        "missing_evidence": list(target.missing_evidence),
        "was_resolved": target.was_resolved,
        "metadata": deepcopy(target.metadata),
        "schema_version": target.schema_version,
    }


def active_target_from_record(record: Mapping[str, object]) -> ActiveTarget:
    """Rebuild an :class:`ActiveTarget` from a persisted record.

    The target is read back exactly as recorded — state, lifecycle, pressure,
    and next action are restored, never re-derived — and every model's own
    bounds checks (plus the enum constructors) reject a malformed record
    instead of letting it into the system.
    """
    if not isinstance(record, Mapping):
        raise ValueError("an active target record must be an object.")
    criteria_raw = record.get("criteria")
    if not isinstance(criteria_raw, list) or not criteria_raw:
        raise ValueError("target record criteria must be a non-empty list.")
    evaluations_raw = record.get("evaluations")
    if not isinstance(evaluations_raw, list):
        raise ValueError("target record evaluations must be a list.")
    return ActiveTarget(
        target_id=_record_str(record, "target_id"),
        intent=_intent_from_record(record.get("intent")),
        criteria=tuple(_criterion_from_record(item) for item in criteria_raw),
        evaluations=tuple(
            _evaluation_from_record(item) for item in evaluations_raw
        ),
        scratch_pad=(
            None
            if record.get("scratch_pad") is None
            else _scratch_pad_from_record(record.get("scratch_pad"))
        ),
        state=TargetState(_record_str(record, "state")),
        lifecycle=TargetLifecycle(_record_str(record, "lifecycle")),
        pressure=_record_int(record, "pressure"),
        next_action=NextCognitiveAction(_record_str(record, "next_action")),
        missing_evidence=_record_str_list(record, "missing_evidence"),
        was_resolved=_record_bool(record, "was_resolved"),
        metadata=_record_metadata(record),
        schema_version=_record_int(record, "schema_version"),
    )


__all__ = [
    "ActiveTarget",
    "active_target_from_record",
    "active_target_to_record",
    "CriterionEvaluation",
    "CriterionKind",
    "CriterionProvenance",
    "CriterionStatus",
    "EvaluationMethod",
    "Intent",
    "IntentKind",
    "NextCognitiveAction",
    "PiggybackSeed",
    "SatisfactionCriterion",
    "ScratchPad",
    "ScratchPadEntry",
    "ScratchEntryKind",
    "ScratchEntryStatus",
    "TargetLifecycle",
    "TargetState",
    "TargetWorkspace",
    "TargetWorkspaceSummary",
]
