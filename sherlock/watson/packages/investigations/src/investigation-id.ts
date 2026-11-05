import { randomUUID } from 'node:crypto';

export type InvestigationId = string & { readonly __brand: 'InvestigationId' };

export function createInvestigationId(): InvestigationId {
  return `inv_${randomUUID()}` as InvestigationId;
}
