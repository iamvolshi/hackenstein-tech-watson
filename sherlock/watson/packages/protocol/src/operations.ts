import type { InvestigationDescriptor } from './investigation-descriptor.js';
import type { EvidenceSubmission } from './evidence-submission.js';
import type { EvidenceDescriptor } from './evidence-descriptor.js';
import type { ConclusionView } from './conclusion-view.js';
import type { ProgressEvent } from './progress-event.js';
import type { HealthResponse } from './health-response.js';
import type { ReplayResult } from './replay-result.js';
import type { WatsonAdvisorRequest } from './advisor-request.js';
import type { WatsonAdvisorReport } from './advisor-report.js';

export interface IWatsonProtocol {
  createInvestigation(): Promise<InvestigationDescriptor>;

  submitEvidence(
    investigationId: string,
    evidence: EvidenceSubmission,
  ): Promise<EvidenceDescriptor>;

  startInvestigation(
    investigationId: string,
  ): Promise<ConclusionView>;

  getStatus(
    investigationId: string,
  ): Promise<InvestigationDescriptor>;

  getProgress(
    investigationId: string,
  ): Promise<readonly ProgressEvent[]>;

  getResult(
    investigationId: string,
  ): Promise<ConclusionView | null>;

  replayInvestigation(
    investigationId: string,
  ): Promise<ReplayResult>;

  cancelInvestigation(
    investigationId: string,
  ): Promise<void>;

  health(): Promise<HealthResponse>;

  advise(request: WatsonAdvisorRequest): Promise<WatsonAdvisorReport>;
}
