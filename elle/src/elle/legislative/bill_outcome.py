"""Bill review outcome records and the external acceptance port.

Shape A: the port makes "external" structural — ELLE literally cannot
accept a Bill on its own authority. It submits propositions through the
port and records whatever outcome comes back as a new append-only record.
The original proposition is never rewritten; rejected outcomes remain
history like everything else.

The port is deliberately anonymous: no authentication, identity, or
workflow semantics. The approval-authority GRAY stays outside.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Protocol, runtime_checkable

from elle._internal import _now_utc, _require_datetime, _require_non_empty_str
from elle.domain.bill import Bill


class BillOutcomeStatus(str, Enum):
    """Terminal and interim outcomes an external authority may report."""

    ACCEPTED = "accepted"
    REJECTED = "rejected"
    UNDER_CONSIDERATION = "under_consideration"


@dataclass(frozen=True)
class BillOutcome:
    """Immutable record of an external authority's consideration outcome.

    A history record only: even ACCEPTED never makes the Bill LAW inside
    ELLE (``Bill.is_law`` remains False). Recording the same outcome twice
    creates two records — outcomes are append-only, never rewritten.
    """

    bill_id: str
    status: BillOutcomeStatus
    decided_at: datetime = field(default_factory=_now_utc)
    external_reference: str = ""
    note: str = ""
    outcome_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        _require_non_empty_str(self.bill_id, "bill_id must be non-empty")
        if not isinstance(self.status, BillOutcomeStatus):
            try:
                object.__setattr__(self, "status", BillOutcomeStatus(self.status))
            except ValueError as exc:
                raise ValueError(f"unsupported bill outcome status: {self.status!r}") from exc
        _require_datetime(self.decided_at, "decided_at must be a datetime")
        if not isinstance(self.external_reference, str):
            raise TypeError("external_reference must be a string")
        if not isinstance(self.note, str):
            raise TypeError("note must be a string")
        _require_non_empty_str(self.outcome_id, "outcome_id must be non-empty")


@runtime_checkable
class BillAcceptancePort(Protocol):
    """External LAW authority. ELLE submits; the port returns outcomes."""

    def submit_bill(self, bill: Bill) -> None:
        """Submit a proposition for external consideration."""
        ...

    def poll_outcome(self, bill_id: str) -> Optional[BillOutcome]:
        """Return the latest known outcome, or None if not yet decided."""
        ...
