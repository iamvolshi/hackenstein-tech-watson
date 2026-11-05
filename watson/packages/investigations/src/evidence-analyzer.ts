import type { EvidenceItem } from './evidence-item.js';
import type { InvestigationResult } from './investigation-result.js';
import type { Claim } from './claim.js';
import type { EvidenceCitation } from './evidence-citation.js';
import type { LlmAnalysisFailedPayload, LlmAnalysisRecordedPayload } from './event-payloads.js';
import { SimpleClaimExtractor } from './simple-claim-extractor.js';

export interface AnalyzedOutput {
  claims: Claim[];
  citations: EvidenceCitation[];
  result: InvestigationResult;
  _analysisRecord?: LlmAnalysisRecordedPayload;
  _analysisFailure?: LlmAnalysisFailedPayload;
}

export class EvidenceAnalyzer {
  private readonly _extractor: SimpleClaimExtractor;

  constructor(extractor?: SimpleClaimExtractor) {
    this._extractor = extractor ?? new SimpleClaimExtractor();
  }

  async analyze(evidence: readonly EvidenceItem[]): Promise<AnalyzedOutput> {
    const claims = this._extractor.extract(evidence);

    const citations: EvidenceCitation[] = [];
    for (const claim of claims) {
      for (const ref of claim.supportingEvidence) {
        citations.push({
          claimId: claim.id,
          evidenceReference: ref,
        });
      }
    }

    const summary = this.buildSummary(claims);
    const confidence = this.calculateConfidence(claims.length);

    const result: InvestigationResult = {
      summary,
      confidence,
      generatedAt: Date.now(),
      claims,
      citations,
    };

    return { claims, citations, result };
  }

  private buildSummary(claims: Claim[]): string {
    if (claims.length === 0) {
      return 'No claims were generated from the available evidence.';
    }

    const single = claims[0];
    if (claims.length === 1 && single) {
      const clean = (single.text.charAt(0).toLowerCase() + single.text.slice(1)).replace(/\.+$/, '');
      return `The available evidence supports the claim that ${clean}.`;
    }

    const prefix = 'The available evidence supports the claims that';
    const clauses = claims.map((c) => {
      const text = c.text.charAt(0).toLowerCase() + c.text.slice(1);
      return text.replace(/\.+$/, '');
    });

    if (clauses.length === 2) {
      return `${prefix} ${clauses[0]} and ${clauses[1]}.`;
    }

    return `${prefix} ${clauses.slice(0, -1).join(', ')}, and ${clauses[clauses.length - 1]}.`;
  }

  private calculateConfidence(claimCount: number): number {
    if (claimCount === 0) return 0;
    if (claimCount === 1) return 0.6;
    if (claimCount === 2) return 0.75;
    return 0.9;
  }
}
