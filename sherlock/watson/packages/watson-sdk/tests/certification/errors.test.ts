import { WatsonClient } from '../../src/index.js';
import {
  ProtocolError,
  InvestigationNotFoundError,
  InvalidStateError,
  EvidenceRejectedError,
  WatsonUnavailableError,
} from '@archetron/watson-protocol';

describe('Error Certification', () => {
  it('ProtocolError has deterministic construction', () => {
    const err = new ProtocolError('message', 'CODE');
    expect(err.message).toBe('message');
    expect(err.code).toBe('CODE');
    expect(err.name).toBe('ProtocolError');
    expect(err).toBeInstanceOf(Error);
  });

  it('ProtocolError inheritance chain is correct', () => {
    const err = new ProtocolError('test', 'T');
    expect(err instanceof Error).toBe(true);
    expect(err instanceof ProtocolError).toBe(true);
  });

  it('InvestigationNotFoundError inheritance', () => {
    const err = new InvestigationNotFoundError('id');
    expect(err instanceof Error).toBe(true);
    expect(err instanceof ProtocolError).toBe(true);
    expect(err instanceof InvestigationNotFoundError).toBe(true);
  });

  it('InvalidStateError inheritance', () => {
    const err = new InvalidStateError('msg');
    expect(err instanceof Error).toBe(true);
    expect(err instanceof ProtocolError).toBe(true);
    expect(err instanceof InvalidStateError).toBe(true);
  });

  it('EvidenceRejectedError inheritance', () => {
    const err = new EvidenceRejectedError('msg');
    expect(err instanceof Error).toBe(true);
    expect(err instanceof ProtocolError).toBe(true);
    expect(err instanceof EvidenceRejectedError).toBe(true);
  });

  it('WatsonUnavailableError inheritance', () => {
    const err = new WatsonUnavailableError();
    expect(err instanceof Error).toBe(true);
    expect(err instanceof ProtocolError).toBe(true);
    expect(err instanceof WatsonUnavailableError).toBe(true);
  });

  it('errors have meaningful messages', () => {
    expect(new InvestigationNotFoundError('inv_1').message).toContain('inv_1');
    expect(new InvalidStateError('invalid transition').message).toBe('invalid transition');
    expect(new EvidenceRejectedError('bad format').message).toBe('bad format');
    expect(new WatsonUnavailableError().message).toBe('Watson is unavailable');
  });

  it('errors have stable codes', () => {
    expect(new InvestigationNotFoundError('x').code).toBe('INVESTIGATION_NOT_FOUND');
    expect(new InvalidStateError('x').code).toBe('INVALID_STATE');
    expect(new EvidenceRejectedError('x').code).toBe('EVIDENCE_REJECTED');
    expect(new WatsonUnavailableError().code).toBe('UNAVAILABLE');
  });

  it('runtime exceptions do not escape public SDK operations', async () => {
    const client = new WatsonClient();

    const operations = [
      () => client.getStatus('bad'),
      () => client.getResult('bad'),
      () => client.replayInvestigation('bad'),
      () => client.submitEvidence('bad', { source: 'x', content: 'y' }),
      () => client.startInvestigation('bad'),
    ];

    for (const op of operations) {
      try {
        await op();
        fail('Expected error but none thrown');
      } catch (err) {
        expect(err instanceof ProtocolError).toBe(true);
      }
    }
  });
});
