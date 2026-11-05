"""ERIE application execution facade.

One composed entry point for the full target-centered path, so an application
can ask a question — or execute a target it already holds, with any number of
criteria — and receive ERIE's result together with its provenance without
reproducing the stage graph::

    from erie.application import execute_question, execute_target

    execution = execute_question("Who signed the contract?", my_adapter)
    execution.state, execution.text, execution.docket_id
    for evidence in execution.supporting_evidence:
        print(evidence.source_reference, evidence.content_reference, evidence.excerpt)

    multi = execute_target(existing_target, my_adapter)   # criterion-level view:
    multi.criterion_support                                # each criterion's outcome

    store = FileExecutionRepository("erie.executions.json")
    execution_id = persist_execution(execution, store)     # == execution.answer_id
    later = load_execution(execution_id, store)            # reads history; never re-answers

This package owns composition only.  Identity, sufficiency, readiness,
rendering, and provenance remain with the packages that already own them
(``erie.target``, ``erie.target.retrieval``, ``erie.docket``) — which is why
the composition lives here rather than inside them: those packages keep
consuming nothing but their own models.

It is reached as ``erie.application`` and deliberately *not* re-exported from
the top-level ``erie`` package.  The established top-level policy is that
``erie`` exposes only the stable ``erie.api`` contracts — the suite enforces
it, asserting that subsystem names never appear in ``erie.__all__``.  Flattening
the execution entry point into the root package would break that boundary, so
consumers import it from the package that owns it.
"""

from __future__ import annotations

from erie.application.exceptions import (
    ExecutionConflictError,
    ExecutionPersistenceError,
)
from erie.application.execution import (
    CriterionSupport,
    ExecutionTarget,
    QuestionExecution,
    execute_question,
    execute_target,
)
from erie.application.persistence import (
    ExecutionRepository,
    FileExecutionRepository,
    load_execution,
    persist_execution,
    question_execution_from_record,
    question_execution_to_record,
)

__all__ = [
    "CriterionSupport",
    "ExecutionConflictError",
    "ExecutionPersistenceError",
    "ExecutionRepository",
    "ExecutionTarget",
    "FileExecutionRepository",
    "QuestionExecution",
    "execute_question",
    "execute_target",
    "load_execution",
    "persist_execution",
    "question_execution_from_record",
    "question_execution_to_record",
]
