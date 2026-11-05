import type { Claim } from './claim.js';
import type { EvidenceCitation } from './evidence-citation.js';

export interface InvestigationResult {
  readonly summary: string;
  readonly confidence: number;
  readonly generatedAt: number;
  readonly claims: readonly Claim[];
  readonly citations: readonly EvidenceCitation[];
}
