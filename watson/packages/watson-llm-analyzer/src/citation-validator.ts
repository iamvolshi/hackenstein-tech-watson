import type { EvidenceItem } from '@archetron/watson-investigations';

export interface CitationSpan {
  evidenceId: string;
  offsetStart: number;
  offsetEnd: number;
}

export interface CitationValidationResult {
  valid: boolean;
  errors: string[];
  verifiedSpans: CitationSpan[];
}

export function validateCitations(
  evidenceItems: readonly EvidenceItem[],
  spans: CitationSpan[],
): CitationValidationResult {
  const errors: string[] = [];
  const verifiedSpans: CitationSpan[] = [];

  const evidenceMap = new Map<string, EvidenceItem>();
  for (const e of evidenceItems) {
    evidenceMap.set(e.id, e);
  }

  for (const span of spans) {
    const item = evidenceMap.get(span.evidenceId);
    if (!item) {
      errors.push(`Evidence ID "${span.evidenceId}" not found in investigation`);
      continue;
    }

    if (!Number.isInteger(span.offsetStart) || !Number.isInteger(span.offsetEnd)) {
      errors.push(`Offset must be integers for evidence "${span.evidenceId}": got [${span.offsetStart}, ${span.offsetEnd}]`);
      continue;
    }

    if (span.offsetStart < 0) {
      errors.push(`Start offset must be >= 0 for evidence "${span.evidenceId}": got ${span.offsetStart}`);
      continue;
    }

    if (span.offsetEnd <= span.offsetStart) {
      errors.push(`End offset (${span.offsetEnd}) must be > start offset (${span.offsetStart}) for evidence "${span.evidenceId}"`);
      continue;
    }

    if (span.offsetEnd > item.content.length) {
      errors.push(`End offset (${span.offsetEnd}) exceeds evidence content length (${item.content.length}) for evidence "${span.evidenceId}"`);
      continue;
    }

    verifiedSpans.push(span);
  }

  return { valid: errors.length === 0, errors, verifiedSpans };
}
