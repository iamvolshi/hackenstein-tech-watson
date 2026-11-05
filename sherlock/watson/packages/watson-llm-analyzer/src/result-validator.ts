import type { EvidenceItem } from '@archetron/watson-investigations';

export interface LlmClaimOutput {
  text: string;
  status: 'supported' | 'unsupported' | 'conflicting';
  confidence: number;
  supportingEvidence: Array<{ evidenceId: string; offsetStart: number; offsetEnd: number }>;
}

export interface LlmResponseOutput {
  summary: string;
  confidence: number;
  claims: LlmClaimOutput[];
}

export interface ValidationError {
  field: string;
  message: string;
}

export function validateLlmResponse(
  parsed: unknown,
): { valid: true; response: LlmResponseOutput; errors: ValidationError[] } | { valid: false; errors: ValidationError[] } {
  const errors: ValidationError[] = [];

  if (typeof parsed !== 'object' || parsed === null) {
    errors.push({ field: 'root', message: 'Response must be a JSON object' });
    return { valid: false, errors };
  }

  const obj = parsed as Record<string, unknown>;

  if (typeof obj.summary !== 'string' || obj.summary.trim().length === 0) {
    errors.push({ field: 'summary', message: 'Summary must be a non-empty string' });
  }

  if (typeof obj.confidence !== 'number' || obj.confidence < 0 || obj.confidence > 1) {
    errors.push({ field: 'confidence', message: 'Confidence must be a number between 0 and 1' });
  }

  if (!Array.isArray(obj.claims)) {
    errors.push({ field: 'claims', message: 'Claims must be an array' });
    return { valid: false, errors } as { valid: false; errors: ValidationError[] };
  }

  const claims: LlmClaimOutput[] = [];

  for (let i = 0; i < obj.claims.length; i++) {
    const claim = obj.claims[i] as Record<string, unknown> | undefined;

    if (typeof claim !== 'object' || claim === null) {
      errors.push({ field: `claims[${i}]`, message: 'Claim must be an object' });
      continue;
    }

    if (typeof claim.text !== 'string' || claim.text.trim().length === 0) {
      errors.push({ field: `claims[${i}].text`, message: 'Claim text must be a non-empty string' });
    }

    if (!['supported', 'unsupported', 'conflicting'].includes(claim.status as string)) {
      errors.push({ field: `claims[${i}].status`, message: `Invalid status: ${claim.status as string}` });
    }

    if (typeof claim.confidence !== 'number' || claim.confidence < 0 || claim.confidence > 1) {
      errors.push({ field: `claims[${i}].confidence`, message: 'Claim confidence must be a number between 0 and 1' });
    }

    if (!Array.isArray(claim.supportingEvidence)) {
      errors.push({ field: `claims[${i}].supportingEvidence`, message: 'supportingEvidence must be an array' });
    }

    claims.push({
      text: typeof claim.text === 'string' ? claim.text : '',
      status: (['supported', 'unsupported', 'conflicting'].includes(claim.status as string) ? claim.status : 'supported') as 'supported',
      confidence: typeof claim.confidence === 'number' ? Math.max(0, Math.min(1, claim.confidence)) : 0,
      supportingEvidence: Array.isArray(claim.supportingEvidence) ? claim.supportingEvidence as LlmClaimOutput['supportingEvidence'] : [],
    });
  }

  return {
    valid: errors.length === 0,
    response: {
      summary: typeof obj.summary === 'string' ? obj.summary : 'Analysis completed.',
      confidence: typeof obj.confidence === 'number' ? Math.max(0, Math.min(1, obj.confidence)) : 0,
      claims,
    },
    errors,
  };
}

export function validateEvidenceIds(
  llmResponse: LlmResponseOutput,
  evidenceItems: readonly EvidenceItem[],
): ValidationError[] {
  const errors: ValidationError[] = [];
  const validIds = new Set(evidenceItems.map((e) => e.id));

  for (let i = 0; i < llmResponse.claims.length; i++) {
    const claim = llmResponse.claims[i];
    if (!claim) continue;
    for (let j = 0; j < claim.supportingEvidence.length; j++) {
      const ref = claim.supportingEvidence[j];
      if (!ref) continue;
      if (!validIds.has(ref.evidenceId)) {
        errors.push({ field: `claims[${i}].supportingEvidence[${j}].evidenceId`, message: `Evidence ID "${ref.evidenceId}" does not exist in this investigation` });
      }
    }
  }

  return errors;
}
