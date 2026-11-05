import { EvidenceAnalyzer } from '@archetron/watson-investigations';
import type { EvidenceItem, Claim, EvidenceCitation, InvestigationResult, LlmAnalysisFailedPayload, LlmAnalysisRecordedPayload } from '@archetron/watson-investigations';
import { ClaimStatus, createClaimId } from '@archetron/watson-investigations';
import type { ModelProvider, ModelCompletionRequest } from './model-provider.js';
import { buildPrompt, PROMPT_TEMPLATE_ID, PROMPT_TEMPLATE_VERSION } from './prompt-builder.js';
import { computeEvidenceSetHash } from './evidence-hash.js';
import { validateCitations } from './citation-validator.js';
import { validateLlmResponse, validateEvidenceIds } from './result-validator.js';

export interface LlmAnalyzerOptions {
  provider: ModelProvider;
  model: string;
  temperature?: number;
  maxTokens?: number;
  timeoutMs?: number;
}

export class LlmAnalyzer extends EvidenceAnalyzer {
  private readonly _provider: ModelProvider;
  private readonly _model: string;
  private readonly _temperature: number;
  private readonly _maxTokens: number;
  private readonly _timeoutMs: number | undefined;

  constructor(options: LlmAnalyzerOptions) {
    super();

    if (!options.provider) {
      throw new Error('LlmAnalyzer requires a provider');
    }
    if (!options.model || options.model.trim().length === 0) {
      throw new Error('LlmAnalyzer requires a non-empty model name');
    }
    if (options.maxTokens !== undefined && (options.maxTokens < 1 || !Number.isInteger(options.maxTokens))) {
      throw new Error('LlmAnalyzer maxTokens must be a positive integer');
    }
    if (options.temperature !== undefined && (options.temperature < 0 || options.temperature > 2)) {
      throw new Error('LlmAnalyzer temperature must be between 0 and 2');
    }

    this._provider = options.provider;
    this._model = options.model;
    this._temperature = options.temperature ?? 0.0;
    this._maxTokens = options.maxTokens ?? 4096;
    this._timeoutMs = options.timeoutMs;
  }

  override async analyze(evidence: readonly EvidenceItem[]) {
    if (evidence.length === 0) {
      return {
        claims: [] as Claim[],
        citations: [] as EvidenceCitation[],
        result: {
          summary: 'No evidence was provided for analysis.',
          confidence: 0,
          generatedAt: Date.now(),
          claims: [],
          citations: [],
        } as InvestigationResult,
      };
    }

    const evidenceSetHash = computeEvidenceSetHash(evidence);
    const prompt = buildPrompt(evidence);

    const request: ModelCompletionRequest = {
      model: this._model,
      systemPrompt: prompt.systemPrompt,
      userPrompt: prompt.userPrompt,
      temperature: this._temperature,
      maxTokens: this._maxTokens,
      timeoutMs: this._timeoutMs,
    };

    let providerResponse;
    try {
      providerResponse = await this._provider.complete(request);
    } catch (err) {
      const failure = this.buildFailurePayload(err, evidenceSetHash);
      return {
        claims: [] as Claim[],
        citations: [] as EvidenceCitation[],
        result: {
          summary: `Analysis failed: ${failure.failMessage}`,
          confidence: 0,
          generatedAt: Date.now(),
          claims: [],
          citations: [],
        } as InvestigationResult,
        _analysisFailure: failure,
      };
    }

    const cleaned = providerResponse.rawContent
      .replace(/^```(?:json)?\s*/i, '')
      .replace(/\s*```$/i, '')
      .trim();

    let parsed: unknown;
    try {
      parsed = JSON.parse(cleaned);
    } catch {
      const failure: LlmAnalysisFailedPayload = {
        failureCategory: 'malformed_response',
        failMessage: 'Provider returned invalid JSON',
        providerId: providerResponse.providerId,
        modelId: providerResponse.model,
        requestedAt: providerResponse.requestedAt,
        completedAt: providerResponse.completedAt,
        partialResponse: providerResponse.rawContent.slice(0, 2000),
      };
      return {
        claims: [] as Claim[],
        citations: [] as EvidenceCitation[],
        result: { summary: 'Analysis failed: malformed response', confidence: 0, generatedAt: Date.now(), claims: [], citations: [] },
        _analysisFailure: failure,
      };
    }

    const validation = validateLlmResponse(parsed);
    if (!validation.valid) {
      const detail = validation.errors.map((e) => `${e.field}: ${e.message}`).join('; ');
      const failure: LlmAnalysisFailedPayload = {
        failureCategory: 'schema_validation_failed',
        failMessage: `Schema validation failed: ${detail}`,
        providerId: providerResponse.providerId,
        modelId: providerResponse.model,
        requestedAt: providerResponse.requestedAt,
        completedAt: providerResponse.completedAt,
        partialResponse: providerResponse.rawContent.slice(0, 2000),
      };
      return {
        claims: [] as Claim[],
        citations: [] as EvidenceCitation[],
        result: { summary: `Analysis failed: ${detail}`, confidence: 0, generatedAt: Date.now(), claims: [], citations: [] },
        _analysisFailure: failure,
      };
    }

    const llmResponse = validation.response;

    // Validate evidence IDs
    const idErrors = validateEvidenceIds(llmResponse, evidence);
    if (idErrors.length > 0) {
      const detail = idErrors.map((e) => `${e.field}: ${e.message}`).join('; ');
      const failure: LlmAnalysisFailedPayload = {
        failureCategory: 'citation_validation_failed',
        failMessage: `Evidence ID validation failed: ${detail}`,
        providerId: providerResponse.providerId,
        modelId: providerResponse.model,
        requestedAt: providerResponse.requestedAt,
        completedAt: providerResponse.completedAt,
        partialResponse: providerResponse.rawContent.slice(0, 2000),
      };
      return {
        claims: [] as Claim[],
        citations: [] as EvidenceCitation[],
        result: { summary: `Analysis failed: ${detail}`, confidence: 0, generatedAt: Date.now(), claims: [], citations: [] },
        _analysisFailure: failure,
      };
    }

    // Validate and verify citations/offsets
    const allSpans = llmResponse.claims.flatMap((c) => c.supportingEvidence.map((ref) => ({
      evidenceId: ref.evidenceId,
      offsetStart: ref.offsetStart,
      offsetEnd: ref.offsetEnd,
    })));
    const citationValidation = validateCitations(evidence, allSpans);

    if (!citationValidation.valid) {
      const detail = citationValidation.errors.join('; ');
      const failure: LlmAnalysisFailedPayload = {
        failureCategory: 'citation_validation_failed',
        failMessage: `Citation validation failed: ${detail}`,
        providerId: providerResponse.providerId,
        modelId: providerResponse.model,
        requestedAt: providerResponse.requestedAt,
        completedAt: providerResponse.completedAt,
        partialResponse: providerResponse.rawContent.slice(0, 2000),
      };
      return {
        claims: [] as Claim[],
        citations: [] as EvidenceCitation[],
        result: { summary: `Analysis failed: ${detail}`, confidence: 0, generatedAt: Date.now(), claims: [], citations: [] },
        _analysisFailure: failure,
      };
    }

    const verifiedSpans = new Map<string, { offsetStart: number; offsetEnd: number }>();
    for (const vs of citationValidation.verifiedSpans) {
      verifiedSpans.set(vs.evidenceId, { offsetStart: vs.offsetStart, offsetEnd: vs.offsetEnd });
    }

    const claims: Claim[] = llmResponse.claims.map((c, index) => {
      let status: ClaimStatus;
      switch (c.status) {
        case 'unsupported': status = ClaimStatus.Unsupported; break;
        case 'conflicting': status = ClaimStatus.Conflicting; break;
        default: status = ClaimStatus.Supported;
      }

      return {
        id: createClaimId({
          evidenceId: c.supportingEvidence[0]?.evidenceId ?? '',
          text: c.text,
          ordinal: index,
        }),
        text: c.text,
        status,
        confidence: c.confidence,
        supportingEvidence: c.supportingEvidence.map((ref) => {
          const verified = verifiedSpans.get(ref.evidenceId);
          return {
            evidenceId: ref.evidenceId,
            offsetStart: verified?.offsetStart ?? ref.offsetStart,
            offsetEnd: verified?.offsetEnd ?? ref.offsetEnd,
          };
        }),
      };
    });

    const citations: EvidenceCitation[] = [];
    for (const claim of claims) {
      for (const ref of claim.supportingEvidence) {
        citations.push({ claimId: claim.id, evidenceReference: ref });
      }
    }

    const result: InvestigationResult = {
      summary: llmResponse.summary,
      confidence: llmResponse.confidence,
      generatedAt: providerResponse.completedAt,
      claims,
      citations,
    };

    const analysisRecord: LlmAnalysisRecordedPayload = {
      providerId: providerResponse.providerId,
      modelId: providerResponse.model,
      responseId: providerResponse.responseId,
      rawProviderResponse: providerResponse.rawContent,
      promptTemplateId: PROMPT_TEMPLATE_ID,
      promptTemplateVersion: PROMPT_TEMPLATE_VERSION,
      promptHash: prompt.promptHash,
      evidenceSetHash,
      temperature: this._temperature,
      maxTokens: this._maxTokens,
      inputTokens: providerResponse.usage?.inputTokens,
      outputTokens: providerResponse.usage?.outputTokens,
      totalTokens: providerResponse.usage?.totalTokens,
      finishReason: providerResponse.finishReason,
      requestedAt: providerResponse.requestedAt,
      completedAt: providerResponse.completedAt,
    };

    return {
      claims,
      citations,
      result,
      _analysisRecord: analysisRecord,
    };
  }

  private buildFailurePayload(err: unknown, _evidenceSetHash: string): LlmAnalysisFailedPayload {
    const msg = err instanceof Error ? err.message : String(err);

    let category: LlmAnalysisFailedPayload['failureCategory'] = 'internal_error';

    if (err instanceof Error) {
      const lower = err.message.toLowerCase();
      if (lower.includes('timeout') || lower.includes('timed out')) category = 'provider_timeout';
      else if (lower.includes('rate limit') || lower.includes('429')) category = 'provider_rate_limited';
      else if (lower.includes('unavailable') || lower.includes('503') || lower.includes('500')) category = 'provider_unavailable';
      else if (lower.includes('unauthorized') || lower.includes('401') || lower.includes('forbidden') || lower.includes('403')) category = 'configuration_error';
      else if (lower.includes('configuration')) category = 'configuration_error';
    }

    return {
      failureCategory: category,
      failMessage: msg.includes('sk-') ? 'Provider authentication error (key redacted)' : msg,
      completedAt: Date.now(),
    };
  }
}
