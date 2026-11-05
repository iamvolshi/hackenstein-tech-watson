import type { EvidenceProvider, EvidenceCollectionRequest, NormalizedEvidence } from './evidence-provider.js';
import type { NormalizationInput } from './evidence-normalizer.js';
import { EvidenceNormalizer } from './evidence-normalizer.js';
import { EvidenceValidator } from './evidence-validator.js';
import { WatsonClient } from '@archetron/watson-sdk';

export interface CollectorOptions {
  readonly submitOnValid: boolean;
  readonly watsonClient: WatsonClient | undefined;
}

export class EvidenceCollector {
  private readonly _normalizer: EvidenceNormalizer;
  private readonly _validator: EvidenceValidator;
  private readonly _options: CollectorOptions;

  constructor(options?: Partial<CollectorOptions>) {
    this._normalizer = new EvidenceNormalizer();
    this._validator = new EvidenceValidator();
    this._options = {
      submitOnValid: options?.submitOnValid ?? true,
      watsonClient: options?.watsonClient,
    };
  }

  async collect(
    provider: EvidenceProvider,
    request: EvidenceCollectionRequest,
  ): Promise<{ collected: NormalizedEvidence[]; failed: string[]; warnings: string[] }> {
    const result = await provider.collect(request);
    const collected: NormalizedEvidence[] = [];
    const failed: string[] = [];
    const warnings: string[] = [...result.metadata.warnings];

    for (const item of result.evidence) {
      // Normalize
      const normalized = this._normalizer.normalize(item as unknown as NormalizationInput);
      // Validate
      const validation = this._validator.validate(normalized);
      if (!validation.valid) {
        failed.push(...validation.errors);
        continue;
      }
      warnings.push(...validation.warnings);
      collected.push(normalized);
    }

    if (this._options.submitOnValid && collected.length > 0 && this._options.watsonClient) {
      for (const item of collected) {
        try {
          await this._options.watsonClient.submitEvidence(item.investigationId, {
            source: item.source,
            content: item.content,
          });
        } catch (err) {
          failed.push(`submission_failed: ${item.id} — ${err instanceof Error ? err.message : String(err)}`);
        }
      }
    }

    return { collected, failed, warnings };
  }
}
