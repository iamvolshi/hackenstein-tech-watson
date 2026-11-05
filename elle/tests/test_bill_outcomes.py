"""OCME-009 acceptance: outcomes are received history, never self-enacted."""

from __future__ import annotations

import pytest

from elle.domain.bill import Bill
from elle.domain.scope import RuleScope
from elle.legislative.bill_outcome import (
    BillAcceptancePort,
    BillOutcome,
    BillOutcomeStatus,
)
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


class _StubPort:
    def __init__(self) -> None:
        self.submitted: list[Bill] = []
        self.outcomes: dict[str, BillOutcome] = {}

    def submit_bill(self, bill: Bill) -> None:
        self.submitted.append(bill)

    def poll_outcome(self, bill_id: str) -> BillOutcome | None:
        return self.outcomes.get(bill_id)


def test_acceptance_flows_through_port_only() -> None:
    assert isinstance(_StubPort(), BillAcceptancePort)
    port = _StubPort()
    bill = Bill.create(
        title="Adopt strict mode",
        proposition="Adopt strict mode everywhere",
        scope=RuleScope.project("proj-law"),
        bill_id="bill-law-1",
    )
    port.submit_bill(bill)
    assert port.poll_outcome("bill-law-1") is None

    decided = BillOutcome(
        bill_id="bill-law-1",
        status=BillOutcomeStatus.ACCEPTED,
        external_reference="LAW-2026-001",
    )
    port.outcomes["bill-law-1"] = decided
    assert port.poll_outcome("bill-law-1") == decided
    # Acceptance never makes the Bill LAW inside ELLE.
    assert bill.is_law is False


def test_outcomes_are_append_only_history() -> None:
    store = InMemoryDevelopmentalHistoryStore()
    first = BillOutcome(bill_id="b", status=BillOutcomeStatus.UNDER_CONSIDERATION)
    second = BillOutcome(bill_id="b", status=BillOutcomeStatus.REJECTED)
    store.record_bill_outcome(first)
    store.record_bill_outcome(first)
    store.record_bill_outcome(second)
    history = store.get_bill_outcomes("b")
    assert len(history) == 3
    assert [o.status for o in history] == [
        BillOutcomeStatus.UNDER_CONSIDERATION,
        BillOutcomeStatus.UNDER_CONSIDERATION,
        BillOutcomeStatus.REJECTED,
    ]


def test_outcome_validation_and_status_coercion() -> None:
    outcome = BillOutcome(bill_id="b", status="accepted")  # type: ignore[arg-type]
    assert outcome.status == BillOutcomeStatus.ACCEPTED
    with pytest.raises(ValueError, match="unsupported bill outcome status"):
        BillOutcome(bill_id="b", status="enacted")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="bill_id must be non-empty"):
        BillOutcome(bill_id="", status=BillOutcomeStatus.REJECTED)


def test_no_engine_path_produces_outcomes() -> None:
    # Acceptance criterion #2: outcomes arrive only as material returned by
    # the port. The slow path exposes no outcome-producing surface.
    from elle.learning.slow_path import SlowPathCoordinator

    assert not hasattr(SlowPathCoordinator, "record_bill_outcome")
    assert not hasattr(SlowPathCoordinator, "submit_bill")
    assert "BillOutcome" not in dir(SlowPathCoordinator)
