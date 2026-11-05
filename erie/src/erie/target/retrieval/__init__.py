"""Target-directed retrieval planning and execution.

Public API::

    plan_retrieval(target) -> RetrievalPlan
    execute_retrieval_plan(plan, adapter) -> RetrievalRun
    bind_evidence_to_criteria(plan, run) -> EvidenceBinding[]
    evaluate_evidence_sufficiency(target, plan, run, bindings) -> SufficiencyReport
    build_retrieval_understanding_report(...) -> UnderstandingReport
    build_retrieval_understanding_seed(understanding) -> RetrievalUnderstandingSeed
    build_answer_readiness_packet(seed) -> AnswerReadinessPacket
    build_supported_answer_draft(packet) -> SupportedAnswerDraft
    render_supported_answer(draft) -> RenderedAnswer
    export_answer_trace(answer) -> AnswerTraceExport

The planner is deterministic: identical targets yield identical plans.
The executor does not retrieve, rank, or judge sufficiency — it runs plan
steps through an adapter and records results.  The binder traces every
candidate back to the criterion that caused the search.
"""

from __future__ import annotations

from erie.target.retrieval.adapter import RetrievalAdapter, RetrievalError
from erie.target.retrieval.answer_trace import (
    ATEXP_PREFIX,
    AnswerTraceExport,
    AnswerTraceExportState,
    answer_trace_export_from_record,
    answer_trace_export_to_record,
    canonical_answer_trace_export_id,
    export_answer_trace,
)
from erie.target.retrieval.binding import EvidenceBinding, bind_evidence_to_criteria
from erie.target.retrieval.draft import (
    CannotAnswerReason,
    SupportedAnswerDraft,
    SupportedAnswerDraftState,
    SupportedAnswerFragment,
    build_supported_answer_draft,
    supported_answer_draft_from_record,
    supported_answer_draft_to_record,
)
from erie.target.retrieval.execution import (
    EvidenceCandidate,
    RetrievalRun,
    RunState,
    StepResultState,
    execute_retrieval_plan,
    retrieval_run_from_record,
    retrieval_run_to_record,
)
from erie.target.retrieval.identity import (
    BINDING_PREFIX,
    CANDIDATE_PREFIX,
    NEED_PREFIX,
    PLAN_PREFIX,
    REPORT_PREFIX,
    RSEED_PREFIX,
    RUN_PREFIX,
    SADFT_PREFIX,
    SAFRG_PREFIX,
    SAREA_PREFIX,
    STEP_PREFIX,
    SUFFICIENCY_PREFIX,
    UNDERSTANDING_PREFIX,
    canonical_binding_id,
    canonical_candidate_id,
    canonical_draft_id,
    canonical_fragment_id,
    canonical_need_id,
    canonical_packet_id,
    canonical_plan_id,
    canonical_reason_id,
    canonical_report_id,
    canonical_retrieval_seed_id,
    canonical_run_id,
    canonical_step_id,
    canonical_sufficiency_id,
    canonical_understanding_id,
)
from erie.target.retrieval.models import (
    CriterionCoverage,
    PlanState,
    RetrievalMode,
    RetrievalNeed,
    RetrievalPlan,
    RetrievalStep,
)
from erie.target.retrieval.planner import plan_retrieval
from erie.target.retrieval.readiness import (
    ARBLK_PREFIX,
    ARING_PREFIX,
    ARPKT_PREFIX,
    AnswerBlocker,
    AnswerIngredient,
    AnswerReadinessPacket,
    AnswerReadinessState,
    answer_readiness_packet_from_record,
    answer_readiness_packet_to_record,
    build_answer_readiness_packet,
    canonical_blocker_id,
    canonical_ingredient_id,
)
from erie.target.retrieval.rendering import (
    RANS_PREFIX,
    RenderedAnswer,
    RenderedAnswerState,
    canonical_rendered_answer_id,
    render_supported_answer,
    rendered_answer_from_record,
    rendered_answer_to_record,
)
from erie.target.retrieval.seed import (
    RetrievalCriterionSeed,
    RetrievalEvidenceSeed,
    RetrievalUnderstandingSeed,
    SeedTrace,
    build_retrieval_understanding_seed,
    retrieval_seed_from_record,
    retrieval_seed_to_record,
)
from erie.target.retrieval.sufficiency import (
    CriterionSufficiency,
    SufficiencyOverallState,
    SufficiencyReport,
    SufficiencyState,
    evaluate_evidence_sufficiency,
)
from erie.target.retrieval.understanding import (
    CriterionUnderstanding,
    EvidenceUnderstanding,
    RetrievalUnderstanding,
    UnderstandingNextAction,
    UnderstandingReport,
    build_retrieval_understanding_report,
    understanding_report_from_record,
    understanding_report_to_record,
)

__all__ = [
    "ARBLK_PREFIX",
    "ARING_PREFIX",
    "ARPKT_PREFIX",
    "ATEXP_PREFIX",
    "AnswerTraceExport",
    "AnswerTraceExportState",
    "BINDING_PREFIX",
    "CANDIDATE_PREFIX",
    "CriterionCoverage",
    "CriterionSufficiency",
    "CriterionUnderstanding",
    "EvidenceBinding",
    "EvidenceCandidate",
    "EvidenceUnderstanding",
    "NEED_PREFIX",
    "PLAN_PREFIX",
    "PlanState",
    "RetrievalAdapter",
    "RetrievalCriterionSeed",
    "RetrievalError",
    "RetrievalEvidenceSeed",
    "RetrievalMode",
    "RetrievalNeed",
    "RetrievalPlan",
    "RetrievalRun",
    "RetrievalStep",
    "RetrievalUnderstanding",
    "RetrievalUnderstandingSeed",
    "RUN_PREFIX",
    "RunState",
    "STEP_PREFIX",
    "SUFFICIENCY_PREFIX",
    "REPORT_PREFIX",
    "RSEED_PREFIX",
    "UNDERSTANDING_PREFIX",
    "AnswerBlocker",
    "AnswerIngredient",
    "AnswerReadinessPacket",
    "AnswerReadinessState",
    "CannotAnswerReason",
    "RANS_PREFIX",
    "RenderedAnswer",
    "RenderedAnswerState",
    "SADFT_PREFIX",
    "SAREA_PREFIX",
    "SAFRG_PREFIX",
    "SupportedAnswerDraft",
    "SupportedAnswerDraftState",
    "SupportedAnswerFragment",
    "SeedTrace",
    "StepResultState",
    "SufficiencyOverallState",
    "SufficiencyReport",
    "SufficiencyState",
    "UnderstandingNextAction",
    "UnderstandingReport",
    "understanding_report_from_record",
    "understanding_report_to_record",
    "bind_evidence_to_criteria",
    "build_answer_readiness_packet",
    "build_retrieval_understanding_report",
    "build_retrieval_understanding_seed",
    "build_supported_answer_draft",
    "canonical_binding_id",
    "canonical_blocker_id",
    "canonical_candidate_id",
    "canonical_draft_id",
    "canonical_fragment_id",
    "canonical_answer_trace_export_id",
    "canonical_ingredient_id",
    "canonical_need_id",
    "canonical_packet_id",
    "canonical_plan_id",
    "canonical_reason_id",
    "canonical_rendered_answer_id",
    "canonical_report_id",
    "canonical_retrieval_seed_id",
    "canonical_run_id",
    "canonical_step_id",
    "canonical_sufficiency_id",
    "canonical_understanding_id",
    "answer_readiness_packet_from_record",
    "answer_readiness_packet_to_record",
    "evaluate_evidence_sufficiency",
    "execute_retrieval_plan",
    "retrieval_run_from_record",
    "retrieval_run_to_record",
    "plan_retrieval",
    "retrieval_seed_from_record",
    "retrieval_seed_to_record",
    "render_supported_answer",
    "rendered_answer_from_record",
    "rendered_answer_to_record",
    "export_answer_trace",
    "answer_trace_export_from_record",
    "answer_trace_export_to_record",
    "supported_answer_draft_from_record",
    "supported_answer_draft_to_record",
]
