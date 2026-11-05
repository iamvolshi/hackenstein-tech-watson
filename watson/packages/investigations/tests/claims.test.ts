import { SimpleClaimExtractor, ClaimStatus } from '../src/index.js';

describe('claim extraction', () => {
  it('one evidence item produces one claim', () => {
    const extractor = new SimpleClaimExtractor();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
    ];

    const claims = extractor.extract(evidence);
    expect(claims).toHaveLength(1);
    expect(claims[0]!.text).toBe('Bob carried a backpack.');
    expect(claims[0]!.status).toBe(ClaimStatus.Supported);
  });

  it('multiple evidence items produce multiple claims', () => {
    const extractor = new SimpleClaimExtractor();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
      { id: 'e2', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob entered the building.', timestamp: 200 },
    ];

    const claims = extractor.extract(evidence);
    expect(claims).toHaveLength(2);
  });

  it('every claim has supporting evidence reference', () => {
    const extractor = new SimpleClaimExtractor();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
    ];

    const claims = extractor.extract(evidence);
    expect(claims[0]!.supportingEvidence).toHaveLength(1);
    expect(claims[0]!.supportingEvidence[0]!.evidenceId).toBe('e1');
    expect(claims[0]!.supportingEvidence[0]!.offsetStart).toBe(0);
    expect(claims[0]!.supportingEvidence[0]!.offsetEnd).toBe('Bob carried a backpack.'.length);
  });
});
