import type { Command, CommandContext, CommandHandler } from '@archetron/watson-commands';
import type { EventFactory } from '@archetron/watson-events';
import type { EventStore } from '@archetron/watson-events';
import type { InvestigationProjection } from './investigation-projection.js';
import type { InvestigationResult } from './investigation-result.js';
import type {
  InvestigationStartedPayload,
  ClaimsGeneratedPayload,
  LlmAnalysisRecordedPayload,
  LlmAnalysisFailedPayload,
  InvestigationCompletedPayload,
} from './event-payloads.js';
import type { InvestigationId } from './investigation-id.js';
import {
  INVESTIGATION_STARTED,
  CLAIMS_GENERATED,
  LLM_ANALYSIS_RECORDED,
  LLM_ANALYSIS_FAILED,
  INVESTIGATION_COMPLETED,
} from './event-types.js';
import { EvidenceAnalyzer } from './evidence-analyzer.js';
import {
  InvestigationNotFound,
  InvalidInvestigationState,
} from './investigation-errors.js';
import { InvestigationStatus } from './investigation-status.js';

export interface RunInvestigationPayload {
  readonly investigationId: InvestigationId;
}

export class RunInvestigationHandler
  implements CommandHandler<RunInvestigationPayload, InvestigationResult>
{
  private readonly _eventFactory: EventFactory;
  private readonly _eventStore: EventStore;
  private readonly _projection: InvestigationProjection;
  private readonly _analyzer: EvidenceAnalyzer;

  constructor(
    eventFactory: EventFactory,
    eventStore: EventStore,
    projection: InvestigationProjection,
    analyzer: EvidenceAnalyzer,
  ) {
    this._eventFactory = eventFactory;
    this._eventStore = eventStore;
    this._projection = projection;
    this._analyzer = analyzer;
  }

  async handle(
    command: Command<RunInvestigationPayload>,
    context: CommandContext,
  ): Promise<InvestigationResult> {
    const { investigationId } = command.payload;
    const existing = this._projection.getById(investigationId);

    if (!existing) {
      throw new InvestigationNotFound(investigationId);
    }

    if (
      existing.status !== InvestigationStatus.Ready &&
      existing.status !== InvestigationStatus.Created
    ) {
      throw new InvalidInvestigationState(
        investigationId,
        `Cannot run investigation in status ${existing.status}`,
      );
    }

    const startedPayload: InvestigationStartedPayload = { investigationId };
    const startedEvent = this._eventFactory.createEvent(
      INVESTIGATION_STARTED,
      startedPayload,
      { source: 'investigations' },
    );

    await this._eventStore.append(startedEvent);
    this._projection.apply(startedEvent);
    context.logger.info(`Investigation started: ${investigationId}`);

    const analyzed = await this._analyzer.analyze(existing.evidence);
    const { claims, citations, result } = analyzed;

    // Emit LLM analysis record event if the analyzer provided one
    if (analyzed._analysisRecord) {
      const recordPayload: LlmAnalysisRecordedPayload = analyzed._analysisRecord;
      const recordEvent = this._eventFactory.createEvent(
        LLM_ANALYSIS_RECORDED,
        recordPayload,
        { source: 'investigations' },
      );
      await this._eventStore.append(recordEvent);
      this._projection.apply(recordEvent);
    }

    // Emit LLM analysis failure event if the analyzer provided one
    if (analyzed._analysisFailure) {
      const failPayload: LlmAnalysisFailedPayload = analyzed._analysisFailure;
      const failEvent = this._eventFactory.createEvent(
        LLM_ANALYSIS_FAILED,
        failPayload,
        { source: 'investigations' },
      );
      await this._eventStore.append(failEvent);
      this._projection.apply(failEvent);

      // If analysis failed, do not emit claims or completion
      context.logger.error(`LLM analysis failed for: ${investigationId}: ${failPayload.failMessage}`);
      throw new InvalidInvestigationState(
        investigationId,
        `Analysis failed: ${failPayload.failMessage}`,
      );
    }

    const claimsPayload: ClaimsGeneratedPayload = {
      investigationId,
      claims,
      citations,
    };
    const claimsEvent = this._eventFactory.createEvent(
      CLAIMS_GENERATED,
      claimsPayload,
      { source: 'investigations' },
    );

    await this._eventStore.append(claimsEvent);
    this._projection.apply(claimsEvent);
    context.logger.info(`Claims generated for: ${investigationId}`);

    const completedPayload: InvestigationCompletedPayload = {
      investigationId,
      result,
    };
    const completedEvent = this._eventFactory.createEvent(
      INVESTIGATION_COMPLETED,
      completedPayload,
      { source: 'investigations' },
    );

    await this._eventStore.append(completedEvent);
    this._projection.apply(completedEvent);
    context.logger.info(`Investigation completed: ${investigationId}`);

    return result;
  }
}
