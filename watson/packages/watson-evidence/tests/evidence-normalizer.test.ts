import { EvidenceNormalizer } from '../src/evidence-normalizer.js';

describe('EvidenceNormalizer', () => {
  it('generates an ID when none is provided', () => {
    const normalizer = new EvidenceNormalizer();
    const result = normalizer.normalize({
      investigationId: 'inv_1',
      source: 'test',
      content: 'test evidence',
      provenance: {
        origin: 'test-origin',
        collectionMethod: 'manual',
        providerId: 'test-provider',
        originalIdentifier: 'orig-1',
      },
    });
    expect(result.id).toBeTruthy();
    expect(result.id).toMatch(/^ev_[a-f0-9]{16}$/);
  });

  it('generates deterministic IDs for same inputs', () => {
    const normalizer = new EvidenceNormalizer();
    const input = {
      investigationId: 'inv_1',
      source: 'test',
      content: 'deterministic evidence',
      provenance: {
        origin: 'test-origin',
        collectionMethod: 'manual',
        providerId: 'test-provider',
        originalIdentifier: 'orig-1',
      },
    };
    const a = normalizer.normalize({ ...input, timestamp: 1000 });
    const b = normalizer.normalize({ ...input, timestamp: 1000 });
    expect(a.id).toBe(b.id);
  });

  it('generates different IDs for different content', () => {
    const normalizer = new EvidenceNormalizer();
    const base = {
      investigationId: 'inv_1',
      source: 'test',
      provenance: {
        origin: 'test-origin',
        collectionMethod: 'manual',
        providerId: 'test-provider',
        originalIdentifier: 'orig-1',
      },
    };
    const a = normalizer.normalize({ ...base, content: 'content A', timestamp: 1000 });
    const b = normalizer.normalize({ ...base, content: 'content B', timestamp: 1000 });
    expect(a.id).not.toBe(b.id);
  });

  it('preserves provided ID', () => {
    const normalizer = new EvidenceNormalizer();
    const result = normalizer.normalize({
      id: 'custom-id',
      investigationId: 'inv_1',
      source: 'test',
      content: 'test evidence',
      provenance: {
        origin: 'test-origin',
        collectionMethod: 'manual',
        providerId: 'test-provider',
        originalIdentifier: 'orig-1',
      },
    });
    expect(result.id).toBe('custom-id');
  });

  it('computes content hash', () => {
    const normalizer = new EvidenceNormalizer();
    const result = normalizer.normalize({
      investigationId: 'inv_1',
      source: 'test',
      content: 'hello world',
      provenance: {
        origin: 'test',
        collectionMethod: 'manual',
        providerId: 'tp',
        originalIdentifier: 'o1',
      },
    });
    expect(result.contentHash).toBeTruthy();
    expect(result.contentHash).toMatch(/^sha256:/);
  });

  it('same content produces same hash', () => {
    const normalizer = new EvidenceNormalizer();
    const a = normalizer.normalize({
      investigationId: 'inv_1', source: 's', content: 'same content',
      provenance: { origin: 'o', collectionMethod: 'm', providerId: 'p', originalIdentifier: 'x' },
    });
    const b = normalizer.normalize({
      investigationId: 'inv_2', source: 's', content: 'same content',
      provenance: { origin: 'o', collectionMethod: 'm', providerId: 'p', originalIdentifier: 'y' },
    });
    expect(a.contentHash).toBe(b.contentHash);
  });

  it('includes provenance in output', () => {
    const normalizer = new EvidenceNormalizer();
    const result = normalizer.normalize({
      investigationId: 'inv_1',
      source: 'test',
      content: 'evidence',
      timestamp: 1000,
      provenance: {
        origin: 'github-issue-42',
        collectionMethod: 'api',
        providerId: 'github',
        originalIdentifier: 'issue-42',
      },
    });
    expect(result.provenance).toEqual({
      origin: 'github-issue-42',
      collectionMethod: 'api',
      providerId: 'github',
      collectedAt: expect.any(Number),
      originalIdentifier: 'issue-42',
    });
  });
});
