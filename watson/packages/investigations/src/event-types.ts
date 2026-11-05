import type { EventType } from '@archetron/watson-events';

export const INVESTIGATION_CREATED = 'investigation.created' as EventType;
export const EVIDENCE_ADDED = 'investigation.evidenceAdded' as EventType;
export const INVESTIGATION_STARTED = 'investigation.started' as EventType;
export const CLAIMS_GENERATED = 'investigation.claimsGenerated' as EventType;
export const LLM_ANALYSIS_RECORDED = 'investigation.llmAnalysisRecorded' as EventType;
export const LLM_ANALYSIS_FAILED = 'investigation.llmAnalysisFailed' as EventType;
export const INVESTIGATION_COMPLETED = 'investigation.completed' as EventType;
export const ADVISOR_CONSULTED = 'advisor.consulted' as EventType;
export const INVESTIGATION_CANCELLED = 'investigation.cancelled' as EventType;
