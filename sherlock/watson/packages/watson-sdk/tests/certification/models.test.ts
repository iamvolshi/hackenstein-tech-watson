import { WatsonClient } from '../../src/index.js';

describe('Model Serialization Certification', () => {
  function roundTrip(value: unknown): unknown {
    return JSON.parse(JSON.stringify(value));
  }

  it('InvestigationDescriptor serializes without loss', async () => {
    const client = new WatsonClient();
    const desc = await client.createInvestigation();
    const json = roundTrip(desc);
    expect(json).toEqual(desc);
  });

  it('EvidenceDescriptor serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    const ev = await client.submitEvidence(inv.id, { source: 'camera', content: 'Recording #1.' });
    const json = roundTrip(ev);
    expect(json).toEqual(ev);
  });

  it('ConclusionView serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'Bob carried a backpack.' });
    await client.submitEvidence(inv.id, { source: 'w', content: 'Bob entered the building.' });
    const conclusion = await client.startInvestigation(inv.id);
    const json = roundTrip(conclusion);
    expect(json).toEqual(conclusion);
  });

  it('ClaimView within Conclusion serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'Evidence A.' });
    await client.startInvestigation(inv.id);
    const conclusion = await client.getResult(inv.id);
    for (const claim of conclusion!.claims) {
      const json = roundTrip(claim);
      expect(json).toEqual(claim);
    }
  });

  it('CitationView within Conclusion serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'Evidence A.' });
    await client.startInvestigation(inv.id);
    const conclusion = await client.getResult(inv.id);
    for (const citation of conclusion!.citations) {
      const json = roundTrip(citation);
      expect(json).toEqual(citation);
    }
  });

  it('EvidenceReferenceView serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'Evidence A.' });
    await client.startInvestigation(inv.id);
    const conclusion = await client.getResult(inv.id);
    for (const claim of conclusion!.claims) {
      for (const ref of claim.supportingEvidence) {
        const json = roundTrip(ref);
        expect(json).toEqual(ref);
      }
    }
  });

  it('ProgressEvent serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const progress = await client.getProgress(inv.id);
    for (const ev of progress) {
      const json = roundTrip(ev);
      expect(json).toEqual(ev);
    }
  });

  it('HealthResponse serializes without loss', async () => {
    const client = new WatsonClient();
    const health = await client.health();
    const json = roundTrip(health);
    expect(json).toEqual(health);
  });

  it('ReplayResult serializes without loss', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const replay = await client.replayInvestigation(inv.id);
    const json = roundTrip(replay);
    expect(json).toEqual(replay);
  });

  it('EvidenceSubmission round-trips through submitEvidence', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    const input = { source: 'document', content: 'Report #42: The suspect was seen.' };
    const output = await client.submitEvidence(inv.id, input);
    expect(output.source).toBe(input.source);
    expect(output.content).toBe(input.content);
  });
});
