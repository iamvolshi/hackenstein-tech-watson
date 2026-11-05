import { WatsonClient } from '../../src/index.js';

describe('Performance Smoke Test', () => {
  it('handles 100 evidence items then replay', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();

    for (let i = 0; i < 100; i++) {
      await client.submitEvidence(inv.id, {
        source: `source_${i}`,
        content: `Evidence item number ${i}: The subject was observed at location ${i}.`,
      });
    }

    const status = await client.getStatus(inv.id);
    expect(status.evidenceCount).toBe(100);

    const conclusion = await client.startInvestigation(inv.id);
    expect(conclusion.claims.length).toBe(100);
    expect(conclusion.citations.length).toBe(100);
    expect(conclusion.confidence).toBe(0.9);

    const progress = await client.getProgress(inv.id);
    expect(progress.length).toBeGreaterThan(0);

    const result = await client.getResult(inv.id);
    expect(result).not.toBeNull();
    expect(result!.claims.length).toBe(100);

    const replay = await client.replayInvestigation(inv.id);
    expect(replay.replayed).toBe(true);
    expect(replay.verified).toBe(true);
    expect(replay.result.summary).toBe(conclusion.summary);
    expect(replay.totalEvents).toBeGreaterThan(0);
  }, 30000);
});
