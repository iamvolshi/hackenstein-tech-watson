import type { InvestigationStatus } from './investigation-status.js';

export interface InvestigationDescriptor {
  readonly id: string;
  readonly status: InvestigationStatus;
  readonly createdAt: string;
  readonly evidenceCount: number;
  readonly hasResult: boolean;
}
