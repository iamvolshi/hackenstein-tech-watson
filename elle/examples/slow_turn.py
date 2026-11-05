"""Runnable ELLE slow-path turn: experience -> rule candidacy, no provider needed.

Run from the repo root:  python examples/slow_turn.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from elle.application.rule_application import RuleApplicationService
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.procedure import Procedure
from elle.domain.scope import RuleScope
from elle.learning.slow_path import SlowPathCoordinator
from elle.persistence.jsonl_store import JsonlDevelopmentalHistoryStore


class CheckpointProcedure(Procedure):
    """A procedure that is always applicable and always satisfied."""

    def is_applicable(self, parcel: object) -> bool:
        return True

    def evaluate(self, parcel: object, **context: object) -> Assessment:
        parcel_id = getattr(parcel, "parcel_id", "unknown")
        _ = parcel_id
        return Assessment.create(
            concern_id="concern-checkpoint",
            procedure_id=self.procedure_id,
            verdict=AssessmentVerdict.SATISFIED,
            rationale="Checkpointing observed",
            confidence=0.9,
        )


def main() -> None:
    scope = RuleScope.project("demo-project")
    concern = Concern.create(
        name="checkpointing",
        dimension="reliability",
        description="Checkpoint often",
        concern_id="concern-checkpoint",
    )
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[
            CheckpointProcedure(
                concern_id=concern.concern_id, description="Checkpoint probe"
            )
        ],
    )

    with tempfile.TemporaryDirectory() as tmp:
        store = JsonlDevelopmentalHistoryStore(Path(tmp) / "history.jsonl")
        event = Event.create("task_completed", payload={"task_id": "T1"})
        result = coordinator.run_progression_turn(
            event=event,
            scope=scope,
            thesis="Completed tasks should checkpoint",
        )
        store.append_event(event)
        store.append_parcel(result.parcel)
        for assessment in result.assessments:
            store.append_assessment(assessment)
        store.record_gossip_transition(result.gossip, note="demo turn")
        store.append_provenance_trace(result.provenance_trace)

        print("gossip state:", result.gossip.state.value)
        print("assessments:", len(result.assessments))
        print("contradiction ratio:", result.signal_profile.contradiction_ratio)
        print("epistemic requested:", result.epistemic_inquiry_requested)

        service = RuleApplicationService(store)
        print("applicable rules:", service.applicable_directives(scope))

        reopened = JsonlDevelopmentalHistoryStore(Path(tmp) / "history.jsonl")
        print("events after reopen:", len(reopened.get_events()))


if __name__ == "__main__":
    main()
