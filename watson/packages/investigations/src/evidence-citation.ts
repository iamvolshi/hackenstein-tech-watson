import type { ClaimId } from './claim-id.js';
import type { EvidenceReference } from './evidence-reference.js';

export interface EvidenceCitation {
  readonly claimId: ClaimId;
  readonly evidenceReference: EvidenceReference;
}
