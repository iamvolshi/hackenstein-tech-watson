import type { ClaimId } from './claim-id.js';
import type { ClaimStatus } from './claim-status.js';
import type { EvidenceReference } from './evidence-reference.js';

export interface Claim {
  readonly id: ClaimId;
  readonly text: string;
  readonly status: ClaimStatus;
  readonly supportingEvidence: readonly EvidenceReference[];
  readonly confidence: number;
}
