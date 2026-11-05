"""Evidence binding — links retrieved candidates back to criteria.

``bind_evidence_to_criteria`` is the deterministic bridge that answers:

> This candidate matters because it was returned by this retrieval step,
> and this retrieval step exists because this criterion was unsatisfied.

Bindings are derived purely from the plan and the execution run — no
model, no ranking, no sufficiency judgment.  Each binding traces a
candidate through step → plan → target → criterion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from erie.target.retrieval.execution import RetrievalRun

from erie.target.retrieval.identity import (
    canonical_binding_id,
)
from erie.target.retrieval.models import (
    RetrievalPlan,
    RetrievalStep,
)

__all__ = [
    "EvidenceBinding",
    "bind_evidence_to_criteria",
]


@dataclass(frozen=True)
class EvidenceBinding:
    """A deterministic mapping between evidence and a satisfaction criterion.

    Every binding says: this candidate was produced by this step, which
    exists because this criterion was unsatisfied.  ``reason`` is
    derivable from the step's reason.
    """

    binding_id: str
    target_id: str
    plan_id: str
    step_id: str
    candidate_id: str
    criterion_id: str
    need_id: str
    evidence_kind: str
    retrieval_mode: str
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)


def _step_lookup(
    plan: RetrievalPlan,
) -> dict[str, RetrievalStep]:
    return {step.step_id: step for step in plan.steps}


def bind_evidence_to_criteria(
    plan: RetrievalPlan,
    run: RetrievalRun,
) -> tuple[EvidenceBinding, ...]:
    """Bind every candidate in a retrieval run to the criteria it may satisfy.

    - A step serving one criterion: each candidate binds to that criterion.
    - A step serving multiple criteria: each candidate binds to *every*
      criterion served by the step.
    - Steps with no candidates (EMPTY, FAILED) produce no bindings.
    """
    if plan is None:
        raise ValueError("Cannot bind evidence for None plan.")
    if run is None:
        raise ValueError("Cannot bind evidence for None run.")
    if run.plan_id != plan.plan_id:
        raise ValueError(
            "Cannot bind evidence from a run belonging to a different plan."
        )
    if run.target_id != plan.target_id:
        raise ValueError(
            "Cannot bind evidence from a run belonging to a different target."
        )

    steps = _step_lookup(plan)
    bindings: list[EvidenceBinding] = []

    for step_result in run.step_results:
        step = steps.get(step_result.step_id)
        if step is None:
            continue
        if not step_result.candidates:
            continue

        for candidate in step_result.candidates:
            for criterion_id in step.criterion_ids:
                bindings.append(
                    EvidenceBinding(
                        binding_id=canonical_binding_id(
                            candidate.candidate_id,
                            criterion_id,
                        ),
                        target_id=step.target_id,
                        plan_id=step.plan_id,
                        step_id=step.step_id,
                        candidate_id=candidate.candidate_id,
                        criterion_id=criterion_id,
                        need_id=step.need_id,
                        evidence_kind=step.expected_evidence_kind,
                        retrieval_mode=step.mode.value,
                        reason=step.reason,
                    )
                )

    return tuple(bindings)
