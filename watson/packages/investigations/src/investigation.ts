import type { InvestigationId } from './investigation-id.js';
import type { InvestigationStatus } from './investigation-status.js';
import type { EvidenceItem } from './evidence-item.js';
import type { InvestigationResult } from './investigation-result.js';
import type { Claim } from './claim.js';
import type { EvidenceCitation } from './evidence-citation.js';

export interface Investigation {
  readonly id: InvestigationId;
  readonly status: InvestigationStatus;
  readonly createdAt: number;
  readonly evidence: readonly EvidenceItem[];
  readonly claims?: readonly Claim[];
  readonly citations?: readonly EvidenceCitation[];
  readonly result?: InvestigationResult;
}
