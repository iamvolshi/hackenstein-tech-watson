import type { InvestigationId } from './investigation-id.js';
import type { EvidenceItem } from './evidence-item.js';
import type { Claim } from './claim.js';
import type { EvidenceCitation } from './evidence-citation.js';
import type { InvestigationResult } from './investigation-result.js';

export interface InvestigationCreatedPayload {
  readonly investigationId: InvestigationId;
  readonly createdAt: number;
}

export interface EvidenceAddedPayload {
  readonly investigationId: InvestigationId;
  readonly evidence: EvidenceItem;
}

export interface InvestigationStartedPayload {
  readonly investigationId: InvestigationId;
}

export interface ClaimsGeneratedPayload {
  readonly investigationId: InvestigationId;
  readonly claims: readonly Claim[];
  readonly citations: readonly EvidenceCitation[];
}

export interface LlmAnalysisRecordedPayload {
  readonly investigationId?: InvestigationId;
  readonly providerId: string;
  readonly modelId: string;
  readonly responseId: string | undefined;
  readonly rawProviderResponse: string;
  readonly promptTemplateId: string;
  readonly promptTemplateVersion: string;
  readonly promptHash: string;
  readonly evidenceSetHash: string;
  readonly temperature: number;
  readonly maxTokens: number;
  readonly inputTokens: number | undefined;
  readonly outputTokens: number | undefined;
  readonly totalTokens: number | undefined;
  readonly finishReason: string | undefined;
  readonly requestedAt: number;
  readonly completedAt: number;
}

export type LlmAnalysisFailureCategory =
  | 'configuration_error'
  | 'provider_timeout'
  | 'provider_unavailable'
  | 'provider_rate_limited'
  | 'provider_rejected'
  | 'malformed_response'
  | 'schema_validation_failed'
  | 'citation_validation_failed'
  | 'internal_error';

export interface LlmAnalysisFailedPayload {
  readonly investigationId?: InvestigationId;
  readonly failureCategory: LlmAnalysisFailureCategory;
  readonly failMessage: string;
  readonly providerId?: string;
  readonly modelId?: string;
  readonly requestedAt?: number;
  readonly completedAt: number;
  readonly partialResponse?: string;
}

export interface InvestigationCompletedPayload {
  readonly investigationId: InvestigationId;
  readonly result: InvestigationResult;
}

export interface AdvisorConsultedPayload {
  readonly consultationId: string;
  readonly contextId: string;
  readonly ambiguity: string;
  readonly context: string | undefined;
  readonly recommendation: string;
  readonly reasoning: string;
  readonly confidence: number;
  readonly requestedAt: number;
  readonly completedAt: number;
}

export interface InvestigationCancelledPayload {
  readonly investigationId: InvestigationId;
  readonly cancelledAt: number;
}
