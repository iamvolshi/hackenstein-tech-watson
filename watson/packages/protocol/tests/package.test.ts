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

describe('@archetron/watson-protocol', () => {
  it('is a valid package', () => {
    expect(PROTOCOL_VERSION).toBe('1.1');
  });

  it('exports expected types', () => {
    expect(PROTOCOL_VERSION).toBeDefined();
    expect(InvestigationStatus).toBeDefined();
    expect(ClaimStatus).toBeDefined();
    expect(ProgressEventType).toBeDefined();
    expect(ProtocolError).toBeDefined();
    expect(InvestigationNotFoundError).toBeDefined();
    expect(InvalidStateError).toBeDefined();
    expect(EvidenceRejectedError).toBeDefined();
    expect(WatsonUnavailableError).toBeDefined();
  });
});
