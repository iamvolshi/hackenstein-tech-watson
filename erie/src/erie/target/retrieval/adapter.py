"""Retrieval adapter protocol — the execution boundary.

A :class:`RetrievalAdapter` executes a single :class:`RetrievalStep` and
returns evidence candidates.  The adapter knows nothing about targets,
sufficiency, or binding — it only retrieves.

Implementations live outside this package (vector DBs, document stores,
search engines, MCP servers, vendor APIs).  ERIE depends only on the
protocol, not on any concrete adapter.

Concurrency and ownership contract (proven over the MCP stdio and
Streamable HTTP runtimes):

- ``retrieve`` may be invoked concurrently.  Concurrency may originate
  from overlapping calls within one MCP session and from simultaneous
  independent MCP client sessions against the same server.
- The adapter owns the synchronization required by its own mutable state.
  ERIE does not serialize, debounce, or otherwise order adapter calls.
- A client disconnect does not guarantee cancellation of an
  already-running synchronous ``retrieve`` call.  Abandoned work runs to
  its own completion (or to a bound the adapter itself enforces) and its
  eventual result is discarded by ERIE; a disconnect is never interpreted
  as an epistemic failure and no abandoned execution is persisted.
- The adapter owns bounds on external work it initiates, including
  network operations, subprocesses, blocking external APIs, and long-held
  external resources.  ERIE adds no timeout, deadline, or cancellation
  machinery to this protocol.
- Transport lifecycle carries no epistemic meaning.  Explicit server
  shutdown waits for consumer-bounded work and never force-cancels a
  running adapter; connect, disconnect, and session end must not be read
  as evidence about the question or the source.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from erie.target.retrieval.models import RetrievalStep

if TYPE_CHECKING:
    from erie.target.retrieval.execution import EvidenceCandidate

__all__ = [
    "RetrievalAdapter",
    "RetrievalError",
]


class RetrievalError(Exception):
    """Raised by an adapter when retrieval fails.

    The executor catches this and records the step as FAILED, preserving
    other step results.
    """


@runtime_checkable
class RetrievalAdapter(Protocol):
    """Protocol for executing retrieval steps.

    The adapter receives the exact :class:`RetrievalStep` and returns a
    list of :class:`EvidenceCandidate` objects (possibly empty).  A
    :class:`RetrievalError` signals failure.

    The adapter must not mutate the step, the target, or any plan state.

    Concurrency: ``retrieve`` may be called concurrently — overlapping
    calls within one MCP session and simultaneous independent client
    sessions.  The adapter owns synchronization of its own state and owns
    bounds on any external work it initiates (network, subprocesses,
    blocking APIs, long-held resources).  A client disconnect does not
    guarantee cancellation of a running synchronous call.  See the module
    docstring for the full contract.
    """

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        """Execute a retrieval step and return evidence candidates.

        Return an empty list when no evidence is found (not ``None``).
        Raise :class:`RetrievalError` on failure.
        """
        ...
