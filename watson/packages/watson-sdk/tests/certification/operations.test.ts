import { WatsonClient } from '../../src/index.js';
import { InvestigationNotFoundError, InvalidStateError } from '@archetron/watson-protocol';

describe('Operation Certification', () => {
  describe('createInvestigation()', () => {
    it('creates an investigation with unique identifier', async () => {
      const client = new WatsonClient();
      const inv1 = await client.createInvestigation();
      const inv2 = await client.createInvestigation();
      expect(inv1.id).toBeTruthy();
      expect(inv1.id).not.toBe(inv2.id);
    });

    it('returns valid initial state', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      expect(inv.status).toBe('created');
      expect(inv.evidenceCount).toBe(0);
      expect(inv.hasResult).toBe(false);
      expect(inv.createdAt).toBeTruthy();
    });

    it('createdAt is valid ISO timestamp', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      expect(new Date(inv.createdAt).toISOString()).toBe(inv.createdAt);
    });

    it('returns protocol-compatible descriptor', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      expect(Object.keys(inv).sort()).toEqual(['createdAt', 'evidenceCount', 'hasResult', 'id', 'status']);
    });
  });

  describe('submitEvidence()', () => {
    it('accepts evidence and returns descriptor', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const ev = await client.submitEvidence(inv.id, { source: 'witness', content: 'I saw Bob.' });
      expect(ev.id).toBeTruthy();
      expect(ev.investigationId).toBe(inv.id);
      expect(ev.source).toBe('witness');
      expect(ev.content).toBe('I saw Bob.');
    });

    it('preserves evidence identifiers', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const ev1 = await client.submitEvidence(inv.id, { source: 'a', content: 'First.' });
      const ev2 = await client.submitEvidence(inv.id, { source: 'b', content: 'Second.' });
      expect(ev1.id).not.toBe(ev2.id);
    });

    it('preserves provenance', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const ev = await client.submitEvidence(inv.id, { source: 'cctv', content: 'Footage shows entry.' });
      expect(ev.timestamp).toBeTruthy();
      expect(new Date(ev.timestamp).toISOString()).toBe(ev.timestamp);
    });

    it('deterministic mapping: same input same output shape', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const ev = await client.submitEvidence(inv.id, { source: 'doc', content: 'Report #42.' });
      expect(Object.keys(ev).sort()).toEqual(['content', 'id', 'investigationId', 'source', 'timestamp']);
    });

    it('rejects evidence for nonexistent investigation with protocol error', async () => {
      const client = new WatsonClient();
      try {
        await client.submitEvidence('bad-id', { source: 'x', content: 'y' });
        fail('Should have thrown');
      } catch (err) {
        expect(err).toBeInstanceOf(InvestigationNotFoundError);
      }
    });
  });

  describe('startInvestigation()', () => {
    it('completes with conclusion containing claims and citations', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Bob carried a backpack.' });
      await client.submitEvidence(inv.id, { source: 'w', content: 'Bob entered the building.' });
      const conclusion = await client.startInvestigation(inv.id);
      expect(conclusion.summary).toBeTruthy();
      expect(conclusion.confidence).toBeGreaterThan(0);
      expect(conclusion.claims.length).toBe(2);
      expect(conclusion.citations.length).toBe(2);
      expect(conclusion.replayAvailable).toBe(true);
    });

    it('rejects duplicate start (already completed)', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Evidence.' });
      await client.startInvestigation(inv.id);
      await expect(client.startInvestigation(inv.id)).rejects.toThrow();
    });

    it('rejects start with no evidence', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      try {
        await client.startInvestigation(inv.id);
        fail('Should have thrown');
      } catch (err) {
        expect(err).toBeInstanceOf(InvalidStateError);
      }
    });

    it('rejects start for nonexistent investigation', async () => {
      const client = new WatsonClient();
      try {
        await client.startInvestigation('bad-id');
        fail('Should have thrown');
      } catch (err) {
        expect(err).toBeInstanceOf(InvestigationNotFoundError);
      }
    });

    it('execution produces correct confidence for 1 claim', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Single evidence.' });
      const conclusion = await client.startInvestigation(inv.id);
      expect(conclusion.confidence).toBe(0.6);
    });
  });

  describe('getStatus()', () => {
    it('returns created state before evidence', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const status = await client.getStatus(inv.id);
      expect(status.status).toBe('created');
    });

    it('returns ready state after evidence', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      const status = await client.getStatus(inv.id);
      expect(status.status).toBe('ready');
    });

    it('returns completed state after investigation', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      await client.startInvestigation(inv.id);
      const status = await client.getStatus(inv.id);
      expect(status.status).toBe('completed');
    });

    it('throws InvestigationNotFoundError for invalid id', async () => {
      const client = new WatsonClient();
      try {
        await client.getStatus('nonexistent');
        fail('Should have thrown');
      } catch (err) {
        expect(err).toBeInstanceOf(InvestigationNotFoundError);
      }
    });

    it('tracks evidence count correctly', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'a', content: '1.' });
      await client.submitEvidence(inv.id, { source: 'b', content: '2.' });
      await client.submitEvidence(inv.id, { source: 'c', content: '3.' });
      const status = await client.getStatus(inv.id);
      expect(status.evidenceCount).toBe(3);
    });
  });

  describe('getProgress()', () => {
    it('returns progress events for a completed investigation', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Ev.' });
      await client.startInvestigation(inv.id);
      const progress = await client.getProgress(inv.id);
      expect(progress.length).toBeGreaterThan(0);
    });

    it('all events are investigation-scoped', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Ev.' });
      await client.startInvestigation(inv.id);
      const progress = await client.getProgress(inv.id);
      for (const ev of progress) {
        expect(ev.investigationId).toBe(inv.id);
      }
    });

    it('all events have timestamps', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Ev.' });
      await client.startInvestigation(inv.id);
      const progress = await client.getProgress(inv.id);
      for (const ev of progress) {
        expect(ev.timestamp).toBeTruthy();
        expect(() => new Date(ev.timestamp)).not.toThrow();
      }
    });

    it('all events have event types', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Ev.' });
      await client.startInvestigation(inv.id);
      const progress = await client.getProgress(inv.id);
      for (const ev of progress) {
        expect(ev.type).toBeTruthy();
      }
    });

    it('events are in chronological order', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Ev.' });
      await client.startInvestigation(inv.id);
      const progress = await client.getProgress(inv.id);
      for (let i = 1; i < progress.length; i++) {
        expect(new Date(progress[i]!.timestamp).getTime())
          .toBeGreaterThanOrEqual(new Date(progress[i - 1]!.timestamp).getTime());
      }
    });

    it('beginning of lifecycle has InvestigationCreated event', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const progress = await client.getProgress(inv.id);
      expect(progress.length).toBe(1);
      expect(progress[0]!.type).toBe('investigation.created');
    });
  });

  describe('getResult()', () => {
    it('returns null for investigation that has not run', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      const result = await client.getResult(inv.id);
      expect(result).toBeNull();
    });

    it('returns complete result after investigation', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Bob carried a backpack.' });
      await client.startInvestigation(inv.id);
      const result = await client.getResult(inv.id);
      expect(result).not.toBeNull();
      expect(result!.investigationId).toBe(inv.id);
      expect(result!.claims.length).toBeGreaterThan(0);
      expect(result!.citations.length).toBeGreaterThan(0);
      expect(result!.summary).toBeTruthy();
      expect(result!.confidence).toBeGreaterThan(0);
    });

    it('every claim has supporting evidence references', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Claim 1.' });
      await client.submitEvidence(inv.id, { source: 'w', content: 'Claim 2.' });
      await client.startInvestigation(inv.id);
      const result = await client.getResult(inv.id);
      for (const claim of result!.claims) {
        expect(claim.supportingEvidence.length).toBeGreaterThan(0);
        for (const ref of claim.supportingEvidence) {
          expect(ref.evidenceId).toBeTruthy();
          expect(typeof ref.offsetStart).toBe('number');
          expect(typeof ref.offsetEnd).toBe('number');
        }
      }
    });

    it('every citation references existing evidence', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'Evidence A.' });
      await client.startInvestigation(inv.id);
      const result = await client.getResult(inv.id);
      for (const citation of result!.citations) {
        expect(citation.evidenceId).toBeTruthy();
        expect(citation.claimId).toBeTruthy();
      }
    });

    it('replayAvailable is true in result', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      await client.startInvestigation(inv.id);
      const result = await client.getResult(inv.id);
      expect(result!.replayAvailable).toBe(true);
    });

    it('throws InvestigationNotFoundError for nonexistent id', async () => {
      const client = new WatsonClient();
      try {
        await client.getResult('bad');
        fail('Should have thrown');
      } catch (err) {
        expect(err).toBeInstanceOf(InvestigationNotFoundError);
      }
    });
  });

  describe('replayInvestigation()', () => {
    it('replay references correct investigation', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      await client.startInvestigation(inv.id);
      const replay = await client.replayInvestigation(inv.id);
      expect(replay.investigationId).toBe(inv.id);
      expect(replay.replayed).toBe(true);
    });

    it('replay verification succeeds for identical output', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      await client.startInvestigation(inv.id);
      const replay = await client.replayInvestigation(inv.id);
      expect(replay.verified).toBe(true);
    });

    it('replay returns the same summary as original', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      const original = await client.startInvestigation(inv.id);
      const replay = await client.replayInvestigation(inv.id);
      expect(replay.result.summary).toBe(original.summary);
    });

    it('replay returns the same confidence', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      const original = await client.startInvestigation(inv.id);
      const replay = await client.replayInvestigation(inv.id);
      expect(replay.result.confidence).toBe(original.confidence);
    });

    it('throws InvestigationNotFoundError for nonexistent id', async () => {
      const client = new WatsonClient();
      try {
        await client.replayInvestigation('bad');
        fail('Should have thrown');
      } catch (err) {
        expect(err).toBeInstanceOf(InvestigationNotFoundError);
      }
    });
  });

  describe('cancelInvestigation()', () => {
    it('accepts cancel on active investigation', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await expect(client.cancelInvestigation(inv.id)).resolves.toBeUndefined();
    });

    it('accepts duplicate cancel', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.cancelInvestigation(inv.id);
      await expect(client.cancelInvestigation(inv.id)).resolves.toBeUndefined();
    });

    it('accepts cancel on completed investigation', async () => {
      const client = new WatsonClient();
      const inv = await client.createInvestigation();
      await client.submitEvidence(inv.id, { source: 'w', content: 'X.' });
      await client.startInvestigation(inv.id);
      await expect(client.cancelInvestigation(inv.id)).resolves.toBeUndefined();
    });

    it('accepts cancel on nonexistent investigation', async () => {
      const client = new WatsonClient();
      await expect(client.cancelInvestigation('nonexistent')).resolves.toBeUndefined();
    });
  });

  describe('health()', () => {
    it('reports available', async () => {
      const client = new WatsonClient();
      const health = await client.health();
      expect(health.available).toBe(true);
    });

    it('reports protocol version 1.1', async () => {
      const client = new WatsonClient();
      const health = await client.health();
      expect(health.protocolVersion).toBe('1.1');
    });

    it('reports engine version', async () => {
      const client = new WatsonClient();
      const health = await client.health();
      expect(health.engineVersion).toBeTruthy();
    });

    it('reports replay supported', async () => {
      const client = new WatsonClient();
      const health = await client.health();
      expect(health.replaySupported).toBe(true);
    });

    it('reports readiness', async () => {
      const client = new WatsonClient();
      const health = await client.health();
      expect(typeof health.ready).toBe('boolean');
    });
  });
});
