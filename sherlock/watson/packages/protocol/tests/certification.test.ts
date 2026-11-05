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
} from '../src/index.js';

describe('Protocol Contract Certification', () => {
  it('protocol version is 1.1', () => {
    expect(PROTOCOL_VERSION).toBe('1.1');
    expect(typeof PROTOCOL_VERSION).toBe('string');
  });

  it('protocol version is frozen', () => {
    expect(() => { (PROTOCOL_VERSION as string) = '2.0'; }).toThrow();
  });

  it('InvestigationStatus enum is complete', () => {
    expect(InvestigationStatus.Created).toBe('created');
    expect(InvestigationStatus.Ready).toBe('ready');
    expect(InvestigationStatus.Running).toBe('running');
    expect(InvestigationStatus.Completed).toBe('completed');
    expect(InvestigationStatus.Failed).toBe('failed');
    expect(InvestigationStatus.Cancelled).toBe('cancelled');
    expect(Object.keys(InvestigationStatus).length).toBe(6);
  });

  it('ClaimStatus enum is complete', () => {
    expect(ClaimStatus.Supported).toBe('supported');
    expect(ClaimStatus.Unsupported).toBe('unsupported');
    expect(ClaimStatus.Conflicting).toBe('conflicting');
    expect(Object.keys(ClaimStatus).length).toBe(3);
  });

  it('ProgressEventType enum has all expected events', () => {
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
    expect(Object.keys(ProgressEventType).length).toBe(10);
  });

  it('ProtocolError is the base error class', () => {
    const err = new ProtocolError('test', 'TEST_CODE');
    expect(err).toBeInstanceOf(Error);
    expect(err.name).toBe('ProtocolError');
    expect(err.message).toBe('test');
    expect(err.code).toBe('TEST_CODE');
  });

  it('InvestigationNotFoundError contains investigationId', () => {
    const err = new InvestigationNotFoundError('inv_123');
    expect(err).toBeInstanceOf(ProtocolError);
    expect(err.code).toBe('INVESTIGATION_NOT_FOUND');
    expect(err.investigationId).toBe('inv_123');
    expect(err.message).toContain('inv_123');
  });

  it('InvalidStateError has correct code', () => {
    const err = new InvalidStateError('bad state');
    expect(err).toBeInstanceOf(ProtocolError);
    expect(err.code).toBe('INVALID_STATE');
    expect(err.message).toBe('bad state');
  });

  it('EvidenceRejectedError has correct code', () => {
    const err = new EvidenceRejectedError('invalid format');
    expect(err).toBeInstanceOf(ProtocolError);
    expect(err.code).toBe('EVIDENCE_REJECTED');
  });

  it('WatsonUnavailableError has correct code', () => {
    const err = new WatsonUnavailableError();
    expect(err).toBeInstanceOf(ProtocolError);
    expect(err.code).toBe('UNAVAILABLE');
  });
});
