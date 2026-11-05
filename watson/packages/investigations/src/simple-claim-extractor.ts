import type { EvidenceItem } from './evidence-item.js';
import type { Claim } from './claim.js';
import { ClaimStatus } from './claim-status.js';
import { createClaimId } from './claim-id.js';
import type { EvidenceReference } from './evidence-reference.js';

export class SimpleClaimExtractor {
  extract(evidence: readonly EvidenceItem[]): Claim[] {
    return evidence.map((item, index) => this.extractClaim(item, index));
  }

  private extractClaim(item: EvidenceItem, ordinal: number): Claim {
    const refs: EvidenceReference[] = [
      {
        evidenceId: item.id,
        offsetStart: 0,
        offsetEnd: item.content.length,
      },
    ];

    return {
      id: createClaimId({ evidenceId: item.id, text: item.content, ordinal }),
      text: item.content,
      status: ClaimStatus.Supported,
      supportingEvidence: refs,
      confidence: 1.0,
    };
  }
}
