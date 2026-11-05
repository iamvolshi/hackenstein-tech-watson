import { WatsonClient } from '../../src/index.js';
import { ProgressEventType } from '@archetron/watson-protocol';

describe('Progress Event Certification', () => {
  it('emits InvestigationCreated on create', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    const events = await client.getProgress(inv.id);
    expect(events.some((e) => e.type === ProgressEventType.InvestigationCreated)).toBe(true);
  });

  it('emits EvidenceAccepted on submit', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    const events = await client.getProgress(inv.id);
    expect(events.some((e) => e.type === ProgressEventType.EvidenceAccepted)).toBe(true);
  });

  it('emits InvestigationCompleted on completion', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    expect(events.some((e) => e.type === ProgressEventType.InvestigationCompleted)).toBe(true);
  });

  it('emits ClaimCreated during investigation', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    expect(events.some((e) => e.type === ProgressEventType.ClaimCreated)).toBe(true);
  });

  it('emits ReasoningComplete after analysis', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    expect(events.some((e) => e.type === ProgressEventType.ReasoningComplete)).toBe(true);
  });

  it('emits TimelineUpdated during investigation', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    expect(events.some((e) => e.type === ProgressEventType.TimelineUpdated)).toBe(true);
  });

  it('no duplicate InvestigationCreated events', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    const events = await client.getProgress(inv.id);
    const created = events.filter((e) => e.type === ProgressEventType.InvestigationCreated);
    expect(created.length).toBe(1);
  });

  it('no duplicate InvestigationCompleted events', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    const completed = events.filter((e) => e.type === ProgressEventType.InvestigationCompleted);
    expect(completed.length).toBe(1);
  });

  it('events maintain chronological order', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    const timestamps = events.map((e) => new Date(e.timestamp).getTime());
    for (let i = 1; i < timestamps.length; i++) {
      expect(timestamps[i]).toBeGreaterThanOrEqual(timestamps[i - 1]!);
    }
  });

  it('different investigations have separate event streams', async () => {
    const client = new WatsonClient();
    const inv1 = await client.createInvestigation();
    const inv2 = await client.createInvestigation();
    const p1 = await client.getProgress(inv1.id);
    const p2 = await client.getProgress(inv2.id);
    for (const ev of p1) {
      expect(ev.investigationId).toBe(inv1.id);
    }
    for (const ev of p2) {
      expect(ev.investigationId).toBe(inv2.id);
    }
  });

  it('all progress events are one of the defined event types', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();
    await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
    await client.startInvestigation(inv.id);
    const events = await client.getProgress(inv.id);
    const validTypes = Object.values(ProgressEventType);
    for (const ev of events) {
      expect(validTypes).toContain(ev.type);
    }
  });
});
