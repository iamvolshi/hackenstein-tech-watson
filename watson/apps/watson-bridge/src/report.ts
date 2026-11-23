/**
 * Watson Bridge — report.
 *
 * Thin adapter only: takes a TRIFACTA ERIE answer plus its K-record
 * citations, feeds each cited fact to Watson as evidence, runs the
 * investigation, and returns Watson's conclusion with the KIDs carried
 * through so every claim traces back to the record.
 *
 * Watson itself is untouched. The default WatsonClient runs the
 * deterministic path (SimpleClaimExtractor, no LLM, no API key). An LLM
 * analyzer is an optional upgrade, not a requirement — see README.
 */
import { WatsonClient } from '@archetron/watson-sdk';
import type { ClaimView } from '@archetron/watson-protocol';

export interface ReportCitationInput {
  /** Human-readable origin of the fact, e.g. "frankenstein" or a filename. */
  readonly source: string;
  /** The fact text, as returned in the ERIE answer's provenance. */
  readonly content: string;
  /** K-record id of the fact. When present it becomes the Watson evidence source. */
  readonly kid?: string;
}

export interface ReportInput {
  /** The question that was asked. */
  readonly question: string;
  /** The ERIE answer text (may be empty). */
  readonly answer?: string;
  /** Cited facts with K-record provenance. May be empty. */
  readonly citations: readonly ReportCitationInput[];
}

export interface ReportEvidenceEntry {
  /** Watson evidence id for this fact. */
  readonly evidenceId: string;
  /** K-record id, or null when the citation carried none. */
  readonly kid: string | null;
  /** Original citation source. */
  readonly source: string;
  readonly content: string;
}

export interface ReportCitationOut {
  readonly claimId: string;
  readonly evidenceId: string;
  /** K-record id behind this citation, or null when the citation carried none. */
  readonly kid: string | null;
  /** Original citation source. */
  readonly source: string;
  readonly offsetStart: number;
  readonly offsetEnd: number;
}

export interface ReportResult {
  /** Watson investigation id, or null when there were no citations to investigate. */
  readonly investigationId: string | null;
  readonly question: string;
  readonly answer: string;
  readonly summary: string;
  readonly confidence: number;
  readonly claims: readonly ClaimView[];
  readonly citations: readonly ReportCitationOut[];
  readonly evidence: readonly ReportEvidenceEntry[];
  readonly generatedAt: string;
  /** Always 'deterministic' — the bridge never calls an LLM. */
  readonly mode: 'deterministic';
}

export class ReportValidationError extends Error {}

/**
 * Map one K-record citation to a Watson evidence submission.
 *
 * The KID is the record identity, so when one is present it becomes the
 * Watson evidence source (`katie:<kid>`). That is what makes the conclusion
 * trace back to the record: Watson's citations point at evidence whose
 * source names the KID. Without a KID the citation's own source is used.
 * The original source is always preserved in the report's evidence map.
 */
export function mapCitationToEvidence(citation: ReportCitationInput): {
  source: string;
  content: string;
} {
  return {
    source: citation.kid ? `katie:${citation.kid}` : citation.source,
    content: citation.content,
  };
}

function validateInput(input: ReportInput): void {
  if (!input || typeof input !== 'object') {
    throw new ReportValidationError('report input must be an object');
  }
  if (!input.question || typeof input.question !== 'string' || input.question.trim().length === 0) {
    throw new ReportValidationError('question is required and must be a non-empty string');
  }
  if (input.answer !== undefined && typeof input.answer !== 'string') {
    throw new ReportValidationError('answer must be a string when provided');
  }
  if (!Array.isArray(input.citations)) {
    throw new ReportValidationError('citations must be an array');
  }
  for (const citation of input.citations) {
    if (!citation || typeof citation !== 'object') {
      throw new ReportValidationError('each citation must be an object');
    }
    if (!citation.source || typeof citation.source !== 'string' || citation.source.trim().length === 0) {
      throw new ReportValidationError('each citation requires a non-empty source');
    }
    if (!citation.content || typeof citation.content !== 'string' || citation.content.trim().length === 0) {
      throw new ReportValidationError('each citation requires non-empty content');
    }
    if (citation.kid !== undefined && typeof citation.kid !== 'string') {
      throw new ReportValidationError('kid must be a string when provided');
    }
  }
}

function emptyResult(input: ReportInput): ReportResult {
  return {
    investigationId: null,
    question: input.question,
    answer: input.answer ?? '',
    summary: 'No cited facts were provided, so there is nothing for Watson to report on.',
    confidence: 0,
    claims: [],
    citations: [],
    evidence: [],
    generatedAt: new Date().toISOString(),
    mode: 'deterministic',
  };
}

/**
 * Run one report: feed the cited facts to Watson and return its conclusion.
 * A fresh WatsonClient (and a fresh investigation) is created per call, so
 * reports never share state. With no citations the call returns a clean
 * empty conclusion instead of erroring — Watson cannot run an investigation
 * with no evidence, and an empty answer is a valid outcome, not a failure.
 */
export async function runReport(input: ReportInput): Promise<ReportResult> {
  validateInput(input);

  if (input.citations.length === 0) {
    return emptyResult(input);
  }

  const client = new WatsonClient();
  const investigation = await client.createInvestigation();

  const evidence: ReportEvidenceEntry[] = [];
  for (const citation of input.citations) {
    const { source, content } = mapCitationToEvidence(citation);
    const descriptor = await client.submitEvidence(investigation.id, { source, content });
    evidence.push({
      evidenceId: descriptor.id,
      kid: citation.kid ?? null,
      source: citation.source,
      content,
    });
  }

  const conclusion = await client.startInvestigation(investigation.id);

  const byEvidenceId = new Map(evidence.map((entry) => [entry.evidenceId, entry]));
  const citations: ReportCitationOut[] = conclusion.citations.map((citation) => {
    const entry = byEvidenceId.get(citation.evidenceId);
    return {
      claimId: citation.claimId,
      evidenceId: citation.evidenceId,
      kid: entry?.kid ?? null,
      source: entry?.source ?? '',
      offsetStart: citation.offsetStart,
      offsetEnd: citation.offsetEnd,
    };
  });

  return {
    investigationId: conclusion.investigationId,
    question: input.question,
    answer: input.answer ?? '',
    summary: conclusion.summary,
    confidence: conclusion.confidence,
    claims: conclusion.claims,
    citations,
    evidence,
    generatedAt: conclusion.generatedAt,
    mode: 'deterministic',
  };
}
