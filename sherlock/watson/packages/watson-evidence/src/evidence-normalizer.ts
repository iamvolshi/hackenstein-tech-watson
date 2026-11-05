import { createHash } from 'node:crypto';
import type { NormalizedEvidence, SourceProvenance } from './evidence-provider.js';

export interface NormalizationInput {
  readonly id?: string;
  readonly investigationId: string;
  readonly source: string;
  readonly content: string;
  readonly timestamp?: number;
  readonly provenance: {
    readonly origin: string;
    readonly collectionMethod: string;
    readonly providerId: string;
    readonly originalIdentifier: string;
  };
}

function generateDeterministicId(investigationId: string, source: string, content: string, timestamp: number): string {
  const canonical = `${investigationId}|${source}|${content}|${timestamp}`;
  const hash = createHash('sha256').update(canonical, 'utf-8').digest('hex');
  return `ev_${hash.slice(0, 16)}`;
}

export class EvidenceNormalizer {
  normalize(input: NormalizationInput): NormalizedEvidence {
    const now = Date.now();

    const timestamp = input.timestamp ?? now;
    const id = input.id ?? generateDeterministicId(input.investigationId, input.source, input.content, timestamp);
    const contentHash = this.computeContentHash(input.content);

    const provenance: SourceProvenance = {
      origin: input.provenance.origin,
      collectionMethod: input.provenance.collectionMethod,
      providerId: input.provenance.providerId,
      collectedAt: now,
      originalIdentifier: input.provenance.originalIdentifier,
    };

    return {
      id,
      investigationId: input.investigationId,
      source: input.source,
      content: input.content,
      timestamp,
      provenance,
      contentHash,
    };
  }

  private computeContentHash(content: string): string {
    const hash = createHash('sha256').update(content, 'utf-8').digest('hex');
    return `sha256:${hash}`;
  }
}
