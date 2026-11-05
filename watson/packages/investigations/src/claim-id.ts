import { canonicalHash } from '@archetron/watson-foundation';

export type ClaimId = string & { readonly __brand: 'ClaimId' };

export function createClaimId(inputs: { evidenceId: string; text: string; ordinal: number }): ClaimId {
  const hash = canonicalHash([inputs.evidenceId, inputs.text, inputs.ordinal]).slice(0, 16);
  return `clm_${hash}` as ClaimId;
}
