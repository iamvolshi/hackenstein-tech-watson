import {
  PROTOCOL_VERSION,
  InvestigationStatus,
  ClaimStatus,
  ProgressEventType,
  ProtocolError,
  InvestigationNotFoundError,
  InvalidStateError,
  EvidenceRejectedError,
  WatsonUnavailableError,
} from '@archetron/watson-protocol';
import { WatsonClient } from '@archetron/watson-sdk';

describe('Consumer Integration: Export Verification', () => {
  it('protocol version is 1.1', () => {
    expect(PROTOCOL_VERSION).toBe('1.1');
  });

  it('InvestigationStatus enum resolves with all values', () => {
    expect(InvestigationStatus.Created).toBe('created');
    expect(InvestigationStatus.Ready).toBe('ready');
    expect(InvestigationStatus.Running).toBe('running');
    expect(InvestigationStatus.Completed).toBe('completed');
    expect(InvestigationStatus.Failed).toBe('failed');
  });

  it('ClaimStatus enum resolves with all values', () => {
    expect(ClaimStatus.Supported).toBe('supported');
    expect(ClaimStatus.Unsupported).toBe('unsupported');
    expect(ClaimStatus.Conflicting).toBe('conflicting');
  });

  it('ProgressEventType enum resolves with all values', () => {
    expect(ProgressEventType.InvestigationCreated).toBe('investigation.created');
    expect(ProgressEventType.EvidenceAccepted).toBe('investigation.evidenceAccepted');
    expect(ProgressEventType.EvidenceRejected).toBe('investigation.evidenceRejected');
    expect(ProgressEventType.ClaimCreated).toBe('investigation.claimCreated');
    expect(ProgressEventType.ContradictionDetected).toBe('investigation.contradictionDetected');
    expect(ProgressEventType.TimelineUpdated).toBe('investigation.timelineUpdated');
    expect(ProgressEventType.ReasoningComplete).toBe('investigation.reasoningComplete');
    expect(ProgressEventType.InvestigationCompleted).toBe('investigation.completed');
    expect(ProgressEventType.ReplayGenerated).toBe('investigation.replayGenerated');
    expect(ProgressEventType.InvestigationFailed).toBe('investigation.failed');
  });

  it('all protocol error classes resolve and extend ProtocolError', () => {
    expect(new InvestigationNotFoundError('x')).toBeInstanceOf(ProtocolError);
    expect(new InvalidStateError('x')).toBeInstanceOf(ProtocolError);
    expect(new EvidenceRejectedError('x')).toBeInstanceOf(ProtocolError);
    expect(new WatsonUnavailableError()).toBeInstanceOf(ProtocolError);
  });

  it('WatsonClient class resolves from SDK', () => {
    expect(typeof WatsonClient).toBe('function');
  });
});

describe('Consumer Integration: Version Compatibility', () => {
  it('protocol and SDK versions are compatible', () => {
    const client = new WatsonClient();
    return client.health().then((health) => {
      expect(health.protocolVersion).toBe(PROTOCOL_VERSION);
      expect(health.protocolVersion).toBe('1.1');
    });
  });
});

describe('Consumer Integration: Full Workflow', () => {
  it('executes complete investigation lifecycle', async () => {
    const client = new WatsonClient();

    // Create
    const inv = await client.createInvestigation();
    expect(inv.id).toBeTruthy();
    expect(inv.status).toBe(InvestigationStatus.Created);
    expect(inv.evidenceCount).toBe(0);
    expect(inv.hasResult).toBe(false);

    // Submit evidence
    await client.submitEvidence(inv.id, { source: 'a', content: 'Evidence A.' });
    await client.submitEvidence(inv.id, { source: 'b', content: 'Evidence B.' });

    // Check status
    const status = await client.getStatus(inv.id);
    expect(status.status).toBe(InvestigationStatus.Ready);
    expect(status.evidenceCount).toBe(2);

    // Start
    const conclusion = await client.startInvestigation(inv.id);
    expect(conclusion.summary).toBeTruthy();
    expect(conclusion.confidence).toBeGreaterThan(0);
    expect(conclusion.claims.length).toBeGreaterThan(0);
    expect(conclusion.citations.length).toBeGreaterThan(0);
    expect(conclusion.replayAvailable).toBe(true);

    // Progress
    const progress = await client.getProgress(inv.id);
    expect(progress.length).toBeGreaterThan(0);
    for (const event of progress) {
      expect(event.investigationId).toBe(inv.id);
      expect(event.timestamp).toBeTruthy();
      expect(event.type).toBeTruthy();
    }

    // Result
    const result = await client.getResult(inv.id);
    expect(result).not.toBeNull();
    expect(result!.investigationId).toBe(inv.id);
    expect(result!.claims.length).toBe(conclusion.claims.length);
    expect(result!.citations.length).toBe(conclusion.citations.length);

    // Replay
    const replay = await client.replayInvestigation(inv.id);
    expect(replay.replayed).toBe(true);
    expect(replay.verified).toBe(true);
    expect(replay.totalEvents).toBeGreaterThan(0);

    // Health
    const health = await client.health();
    expect(health.available).toBe(true);
    expect(health.protocolVersion).toBe('1.1');
    expect(health.replaySupported).toBe(true);
  });

  it('handles errors correctly', async () => {
    const client = new WatsonClient();

    // InvestigationNotFoundError
    try {
      await client.getStatus('nonexistent');
      fail('Should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(InvestigationNotFoundError);
      expect(err).toBeInstanceOf(ProtocolError);
      expect((err as InvestigationNotFoundError).code).toBe('INVESTIGATION_NOT_FOUND');
    }

    // InvalidStateError
    const inv = await client.createInvestigation();
    try {
      await client.startInvestigation(inv.id);
      fail('Should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(InvalidStateError);
      expect(err).toBeInstanceOf(ProtocolError);
      expect((err as InvalidStateError).code).toBe('INVALID_STATE');
    }
  });

  it('cancel is idempotent', async () => {
    const client = new WatsonClient();
    const inv = await client.createInvestigation();

    await client.cancelInvestigation(inv.id);
    await client.cancelInvestigation(inv.id);
    await client.cancelInvestigation('nonexistent');
  });
});
