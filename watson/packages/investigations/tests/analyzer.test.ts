import { EvidenceAnalyzer } from '../src/index.js';

describe('EvidenceAnalyzer', () => {
  function withoutClaimIds(claims: readonly { id: string; text: string; status: string; supportingEvidence: readonly unknown[]; confidence: number }[]) {
    return claims.map(({ id: _id, ...rest }) => rest);
  }

  function withoutCitationClaimIds(citations: readonly { claimId: string; evidenceReference: unknown }[]) {
    return citations.map(({ claimId: _cid, ...rest }) => rest);
  }

  it('returns deterministic output for same input', async () => {
    const analyzer = new EvidenceAnalyzer();
    const evidence = [
      { id: '1', investigationId: 'inv_1' as never, source: 'witness', content: 'I saw Bob.', timestamp: 100 },
      { id: '2', investigationId: 'inv_1' as never, source: 'witness', content: 'He carried a backpack.', timestamp: 200 },
    ];

    const r1 = await analyzer.analyze(evidence);
    const r2 = await analyzer.analyze(evidence);

    expect(r1.result.summary).toBe(r2.result.summary);
    expect(r1.result.confidence).toBe(r2.result.confidence);
    expect(withoutClaimIds(r1.claims)).toEqual(withoutClaimIds(r2.claims));
    expect(withoutCitationClaimIds(r1.citations)).toEqual(withoutCitationClaimIds(r2.citations));
  });

  it('each evidence item becomes one claim', async () => {
    const analyzer = new EvidenceAnalyzer();
    const evidence = [
      { id: '1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
      { id: '2', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob entered the building.', timestamp: 200 },
    ];

    const { claims, result } = await analyzer.analyze(evidence);
    expect(claims).toHaveLength(2);
    expect(result.claims).toHaveLength(2);
  });

  it('every claim references evidence', async () => {
    const analyzer = new EvidenceAnalyzer();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
    ];

    const { claims } = await analyzer.analyze(evidence);
    expect(claims[0]!.supportingEvidence).toHaveLength(1);
    expect(claims[0]!.supportingEvidence[0]!.evidenceId).toBe('e1');
  });

  it('every citation points to existing evidence', async () => {
    const analyzer = new EvidenceAnalyzer();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
      { id: 'e2', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob entered the building.', timestamp: 200 },
    ];

    const { citations, claims } = await analyzer.analyze(evidence);
    expect(citations).toHaveLength(2);
    for (const citation of citations) {
      const claimExists = claims.some((c) => c.id === citation.claimId);
      expect(claimExists).toBe(true);
    }
  });

  it('summary is built from claims', async () => {
    const analyzer = new EvidenceAnalyzer();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
    ];

    const { result } = await analyzer.analyze(evidence);
    expect(result.summary).toBe('The available evidence supports the claim that bob carried a backpack.');
  });

  it('confidence is deterministic based on claim count', async () => {
    const analyzer = new EvidenceAnalyzer();

    const r0 = await analyzer.analyze([]);
    expect(r0.result.confidence).toBe(0);

    const r1 = await analyzer.analyze([
      { id: 'e1', investigationId: 'inv_1' as never, source: 'w', content: 'a', timestamp: 1 },
    ]);
    expect(r1.result.confidence).toBe(0.6);

    const r2 = await analyzer.analyze([
      { id: 'e1', investigationId: 'inv_1' as never, source: 'w', content: 'a', timestamp: 1 },
      { id: 'e2', investigationId: 'inv_1' as never, source: 'w', content: 'b', timestamp: 2 },
    ]);
    expect(r2.result.confidence).toBe(0.75);

    const r3 = await analyzer.analyze([
      { id: 'e1', investigationId: 'inv_1' as never, source: 'w', content: 'a', timestamp: 1 },
      { id: 'e2', investigationId: 'inv_1' as never, source: 'w', content: 'b', timestamp: 2 },
      { id: 'e3', investigationId: 'inv_1' as never, source: 'w', content: 'c', timestamp: 3 },
    ]);
    expect(r3.result.confidence).toBe(0.9);
  });

  it('result contains claims and citations', async () => {
    const analyzer = new EvidenceAnalyzer();
    const evidence = [
      { id: 'e1', investigationId: 'inv_1' as never, source: 'witness', content: 'Bob carried a backpack.', timestamp: 100 },
    ];

    const { result } = await analyzer.analyze(evidence);
    expect(result.claims).toBeDefined();
    expect(result.citations).toBeDefined();
    expect(result.claims.length).toBeGreaterThan(0);
    expect(result.citations.length).toBeGreaterThan(0);
  });
});
