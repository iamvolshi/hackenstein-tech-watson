import { WatsonClient } from '../src/index.js';

describe('WatsonClient integration', () => {
  it('full investigation lifecycle', async () => {
    const client = new WatsonClient();

    const desc = await client.createInvestigation();
    expect(desc.id).toBeTruthy();
    expect(desc.status).toBe('created');
    expect(desc.evidenceCount).toBe(0);
    expect(desc.hasResult).toBe(false);

    const ev1 = await client.submitEvidence(desc.id, { source: 'witness', content: 'Bob carried a backpack.' });
    expect(ev1.id).toBeTruthy();
    expect(ev1.content).toBe('Bob carried a backpack.');

    const ev2 = await client.submitEvidence(desc.id, { source: 'witness', content: 'Bob entered the building.' });
    expect(ev2.id).toBeTruthy();

    const status = await client.getStatus(desc.id);
    expect(status.evidenceCount).toBe(2);

    const conclusion = await client.startInvestigation(desc.id);
    expect(conclusion.investigationId).toBe(desc.id);
    expect(conclusion.summary).toBeTruthy();
    expect(conclusion.confidence).toBeGreaterThan(0);
    expect(conclusion.claims.length).toBe(2);
    expect(conclusion.citations.length).toBe(2);
    expect(conclusion.replayAvailable).toBe(true);

    const result = await client.getResult(desc.id);
    expect(result).not.toBeNull();
    expect(result!.summary).toBe(conclusion.summary);

    const progress = await client.getProgress(desc.id);
    expect(progress.length).toBeGreaterThan(0);

    const replay = await client.replayInvestigation(desc.id);
    expect(replay.replayed).toBe(true);
    expect(replay.verified).toBe(true);
    expect(replay.totalEvents).toBeGreaterThan(0);
    expect(replay.result.summary).toBe(conclusion.summary);
  });

  it('health returns available', async () => {
    const client = new WatsonClient();
    const health = await client.health();
    expect(health.available).toBe(true);
    expect(health.protocolVersion).toBe('1.1');
    expect(health.replaySupported).toBe(true);
  });

  it('throws when investigation not found', async () => {
    const client = new WatsonClient();
    await expect(client.getStatus('nonexistent')).rejects.toThrow();
  });

  it('throws when submitting evidence to nonexistent investigation', async () => {
    const client = new WatsonClient();
    await expect(
      client.submitEvidence('nonexistent', { source: 'test', content: 'test' }),
    ).rejects.toThrow();
  });

  it('throws when running investigation with no evidence', async () => {
    const client = new WatsonClient();
    const desc = await client.createInvestigation();
    await expect(client.startInvestigation(desc.id)).rejects.toThrow();
  });

  it('cancels an investigation and transitions to cancelled state', async () => {
    const client = new WatsonClient();
    const desc = await client.createInvestigation();
    await client.submitEvidence(desc.id, { source: 'witness', content: 'Evidence.' });
    await client.cancelInvestigation(desc.id);

    const status = await client.getStatus(desc.id);
    expect(status.status).toBe('cancelled');
  });

  it('cancel is idempotent on already-cancelled investigation', async () => {
    const client = new WatsonClient();
    const desc = await client.createInvestigation();
    await client.submitEvidence(desc.id, { source: 'witness', content: 'Evidence.' });

    await client.cancelInvestigation(desc.id);
    await client.cancelInvestigation(desc.id);

    const status = await client.getStatus(desc.id);
    expect(status.status).toBe('cancelled');
  });

  it('cancel is idempotent on nonexistent investigation', async () => {
    const client = new WatsonClient();
    await client.cancelInvestigation('nonexistent-id');
  });

  it('advise returns an advisor report', async () => {
    const client = new WatsonClient();
    const report = await client.advise({
      contextId: 'test-context',
      ambiguity: 'The evidence is inconclusive.',
    });
    expect(report.consultationId).toBeTruthy();
    expect(report.contextId).toBe('test-context');
    expect(report.recommendation).toBeTruthy();
    expect(report.reasoning).toBeTruthy();
    expect(report.confidence).toBeGreaterThanOrEqual(0);
    expect(report.confidence).toBeLessThanOrEqual(1);
    expect(report.replayAvailable).toBe(true);
  });

  it('advise with optional context', async () => {
    const client = new WatsonClient();
    const report = await client.advise({
      contextId: 'ctx-1',
      ambiguity: 'Ambiguity to resolve',
      context: 'Additional context about the case',
    });
    expect(report.consultationId).toBeTruthy();
  });

  it('advise throws on empty contextId', async () => {
    const client = new WatsonClient();
    await expect(
      client.advise({ contextId: '', ambiguity: 'Some ambiguity' }),
    ).rejects.toThrow();
  });

  it('advise throws on empty ambiguity', async () => {
    const client = new WatsonClient();
    await expect(
      client.advise({ contextId: 'ctx', ambiguity: '' }),
    ).rejects.toThrow();
  });
});
