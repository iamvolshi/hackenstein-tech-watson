import { EvidenceValidator } from '../src/evidence-validator.js';
import type { NormalizedEvidence } from '../src/evidence-provider.js';

function makeEvidence(overrides?: Partial<NormalizedEvidence>): NormalizedEvidence {
  return {
    id: 'ev_1',
    investigationId: 'inv_1',
    source: 'witness',
    content: 'I saw the suspect.',
    timestamp: Date.now(),
    provenance: {
      origin: 'interview',
      collectionMethod: 'manual',
      providerId: 'filesystem',
      collectedAt: Date.now(),
      originalIdentifier: 'file-1',
    },
    contentHash: 'fnv1a:abc123',
    ...overrides,
  };
}

describe('EvidenceValidator', () => {
  it('validates valid evidence', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence());
    expect(result.valid).toBe(true);
    expect(result.errors).toHaveLength(0);
  });

  it('rejects empty ID', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ id: '' }));
    expect(result.valid).toBe(false);
    expect(result.errors).toContain('Evidence ID must be non-empty');
  });

  it('rejects empty content', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ content: '' }));
    expect(result.valid).toBe(false);
    expect(result.errors).toContain('Evidence content must be non-empty');
  });

  it('rejects empty source', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ source: '' }));
    expect(result.valid).toBe(false);
    expect(result.errors).toContain('Evidence source must be non-empty');
  });

  it('rejects invalid timestamp', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ timestamp: -1 }));
    expect(result.valid).toBe(false);
    expect(result.errors).toContain('Evidence timestamp must be a positive number');
  });

  it('rejects NaN timestamp', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ timestamp: NaN }));
    expect(result.valid).toBe(false);
  });

  it('rejects missing provenance', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ provenance: undefined as never }));
    expect(result.valid).toBe(false);
    expect(result.errors).toContain('Evidence must have provenance');
  });

  it('warns on future timestamp', () => {
    const validator = new EvidenceValidator();
    const result = validator.validate(makeEvidence({ timestamp: Date.now() + 99999999 }));
    expect(result.valid).toBe(true);
    expect(result.warnings.length).toBeGreaterThan(0);
  });

  it('validates batch: passes all valid', () => {
    const validator = new EvidenceValidator();
    const result = validator.validateBatch([makeEvidence(), makeEvidence({ id: 'ev_2' })]);
    expect(result.valid).toBe(true);
  });

  it('validates batch: rejects if any invalid', () => {
    const validator = new EvidenceValidator();
    const result = validator.validateBatch([makeEvidence(), makeEvidence({ id: '' })]);
    expect(result.valid).toBe(false);
    expect(result.errors.length).toBeGreaterThan(0);
  });
});
