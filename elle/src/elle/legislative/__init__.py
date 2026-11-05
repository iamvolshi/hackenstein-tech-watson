"""External acceptance port for Bill outcomes (OCME-009, Shape A).

ELLE never enacts: acceptance is received from outside through the port and
recorded as append-only history. An accepted proposition does not become LAW
inside ELLE — LAW lives in the external system. ``Bill.is_law`` stays False.
"""

from elle.legislative.bill_outcome import (
    BillAcceptancePort,
    BillOutcome,
    BillOutcomeStatus,
)

__all__ = ["BillAcceptancePort", "BillOutcome", "BillOutcomeStatus"]
