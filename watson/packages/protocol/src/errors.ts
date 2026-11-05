export class ProtocolError extends Error {
  override name = 'ProtocolError';
  readonly code: string;

  constructor(message: string, code: string, cause?: unknown) {
    super(message, cause !== undefined ? { cause } : undefined);
    this.code = code;
  }
}

export class InvestigationNotFoundError extends ProtocolError {
  override name = 'InvestigationNotFoundError';
  readonly investigationId: string;

  constructor(investigationId: string) {
    super(`Investigation not found: ${investigationId}`, 'INVESTIGATION_NOT_FOUND');
    this.investigationId = investigationId;
  }
}

export class InvalidStateError extends ProtocolError {
  override name = 'InvalidStateError';

  constructor(message: string, cause?: unknown) {
    super(message, 'INVALID_STATE', cause);
  }
}

export class EvidenceRejectedError extends ProtocolError {
  override name = 'EvidenceRejectedError';

  constructor(reason: string) {
    super(reason, 'EVIDENCE_REJECTED');
  }
}

export class WatsonUnavailableError extends ProtocolError {
  override name = 'WatsonUnavailableError';

  constructor() {
    super('Watson is unavailable', 'UNAVAILABLE');
  }
}
