import type { NormalizedEvidence } from './evidence-provider.js';

export interface EvidenceValidationResult {
  readonly valid: boolean;
  readonly errors: readonly string[];
  readonly warnings: readonly string[];
}

export class EvidenceValidator {
  validate(evidence: NormalizedEvidence): EvidenceValidationResult {
    const errors: string[] = [];
    const warnings: string[] = [];

    if (!evidence.id || evidence.id.trim().length === 0) {
      errors.push('Evidence ID must be non-empty');
    }

    if (!evidence.content || evidence.content.trim().length === 0) {
      errors.push('Evidence content must be non-empty');
    }

    if (!evidence.source || evidence.source.trim().length === 0) {
      errors.push('Evidence source must be non-empty');
    }

    if (evidence.timestamp <= 0 || isNaN(evidence.timestamp)) {
      errors.push('Evidence timestamp must be a positive number');
    }

    if (evidence.timestamp > Date.now() + 86400000) {
      warnings.push('Evidence timestamp is in the future (more than 24h ahead)');
    }

    if (!evidence.provenance) {
      errors.push('Evidence must have provenance');
    } else {
      if (!evidence.provenance.origin || evidence.provenance.origin.trim().length === 0) {
        errors.push('Provenance origin must be non-empty');
      }
      if (!evidence.provenance.collectionMethod || evidence.provenance.collectionMethod.trim().length === 0) {
        errors.push('Provenance collection method must be non-empty');
      }
      if (!evidence.provenance.providerId || evidence.provenance.providerId.trim().length === 0) {
        errors.push('Provenance provider ID must be non-empty');
      }
    }

    if (!evidence.contentHash || evidence.contentHash.trim().length === 0) {
      warnings.push('Evidence missing content hash');
    }

    return { valid: errors.length === 0, errors, warnings };
  }

  validateBatch(items: readonly NormalizedEvidence[]): EvidenceValidationResult {
    const allErrors: string[] = [];
    const allWarnings: string[] = [];

    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (!item) continue;
      const result = this.validate(item);
      for (const err of result.errors) {
        allErrors.push(`[${i}] ${err}`);
      }
      for (const warn of result.warnings) {
        allWarnings.push(`[${i}] ${warn}`);
      }
    }

    return { valid: allErrors.length === 0, errors: allErrors, warnings: allWarnings };
  }
}
