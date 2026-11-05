import type { ClaimStatus } from './claim-status.js';

export interface EvidenceReferenceView {
  readonly evidenceId: string;
  readonly offsetStart: number;
  readonly offsetEnd: number;
}

export interface ClaimView {
  readonly id: string;
  readonly text: string;
  readonly status: ClaimStatus;
  readonly confidence: number;
  readonly supportingEvidence: readonly EvidenceReferenceView[];
}
