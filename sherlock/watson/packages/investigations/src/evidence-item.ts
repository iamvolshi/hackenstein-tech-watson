import type { InvestigationId } from './investigation-id.js';

export interface EvidenceItem {
  readonly id: string;
  readonly investigationId: InvestigationId;
  readonly source: string;
  readonly content: string;
  readonly timestamp: number;
}
