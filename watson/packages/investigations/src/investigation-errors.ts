import type { InvestigationId } from './investigation-id.js';

export class InvestigationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'InvestigationError';
  }
}

export class InvalidInvestigationState extends InvestigationError {
  override name: string = 'InvalidInvestigationState';
  readonly investigationId: InvestigationId;

  constructor(investigationId: InvestigationId, message: string) {
    super(`Investigation ${investigationId}: ${message}`);
    this.investigationId = investigationId;
  }
}

export class InvestigationNotFound extends InvestigationError {
  override name: string = 'InvestigationNotFound';
  readonly investigationId: InvestigationId;

  constructor(investigationId: InvestigationId) {
    super(`Investigation not found: ${investigationId}`);
    this.investigationId = investigationId;
  }
}

export class ClaimGenerationError extends InvestigationError {
  override name: string = 'ClaimGenerationError';
}

export class EvidenceReferenceError extends InvestigationError {
  override name: string = 'EvidenceReferenceError';
}
