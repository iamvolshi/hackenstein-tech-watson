import { randomUUID } from 'node:crypto';
import { InMemoryEventStore } from '@archetron/watson-persistence';
import type { EventStore } from '@archetron/watson-events';
import { EventFactory } from '@archetron/watson-events';
import { CommandRegistry, CommandDispatcher } from '@archetron/watson-commands';
import type { ServiceProvider } from '@archetron/watson-container';
import { SystemClock } from '@archetron/watson-scheduler';
import { HealthRegistry, HealthEvaluator } from '@archetron/watson-health';
import type { EvaluationIdGenerator, TimeoutProvider } from '@archetron/watson-health';
import { HealthCheckType, HealthStatus } from '@archetron/watson-health';
import {
  InvestigationProjection,
  CreateInvestigationHandler,
  AddEvidenceHandler,
  RunInvestigationHandler,
  EvidenceAnalyzer,
  InvestigationHealthCheck,
  InvestigationStatus as InternalStatus,
  ADVISOR_CONSULTED,
  INVESTIGATION_CANCELLED,
} from '@archetron/watson-investigations';
import type {
  InvestigationId,
  Investigation,
  AdvisorConsultedPayload,
  InvestigationCancelledPayload,
} from '@archetron/watson-investigations';
import {
  ReplayEngine,
  EventStoreReplaySource,
} from '@archetron/watson-replay';
import { NoopLogger } from '@archetron/watson-logging';
import type { Logger } from '@archetron/watson-logging';
import {
  PROTOCOL_VERSION,
  InvestigationStatus,
  ClaimStatus,
  ProgressEventType,
  InvestigationNotFoundError,
  InvalidStateError,
} from '@archetron/watson-protocol';
import type {
  IWatsonProtocol,
  InvestigationDescriptor,
  EvidenceSubmission,
  EvidenceDescriptor,
  ConclusionView,
  ClaimView,
  CitationView,
  ProgressEvent,
  HealthResponse,
  ReplayResult,
  WatsonAdvisorRequest,
  WatsonAdvisorReport,
} from '@archetron/watson-protocol';
import type { WatsonClientOptions } from './watson-client-options.js';
import { ProgressCollector } from './progress-collector.js';

export class WatsonClient implements IWatsonProtocol {
  private readonly _logger: Logger;
  private readonly _config: Readonly<Record<string, unknown>>;
  private readonly _eventStore: EventStore;
  private readonly _eventFactory: EventFactory;
  private readonly _projection: InvestigationProjection;
  private readonly _analyzer: EvidenceAnalyzer;
  private readonly _commandDispatcher: CommandDispatcher;
  private readonly _healthEvaluator: HealthEvaluator;
  private readonly _replayEngine: ReplayEngine;
  private readonly _progress: ProgressCollector;

  constructor(options?: WatsonClientOptions) {
    this._logger = options?.logger ?? new NoopLogger();
    this._config = options?.config ?? {};
    this._eventStore = new InMemoryEventStore();
    this._eventFactory = new EventFactory();
    this._projection = new InvestigationProjection();
    this._analyzer = options?.analyzer ?? new EvidenceAnalyzer();
    this._progress = new ProgressCollector();

    const registry = new CommandRegistry();
    registry.register('investigation.create', new CreateInvestigationHandler(
      this._eventFactory, this._eventStore, this._projection,
    ));
    registry.register('investigation.addEvidence', new AddEvidenceHandler(
      this._eventFactory, this._eventStore, this._projection,
    ));
    registry.register('investigation.run', new RunInvestigationHandler(
      this._eventFactory, this._eventStore, this._projection, this._analyzer,
    ));

    const serviceProvider: ServiceProvider = {
      resolve: () => { throw new Error('not implemented'); },
    };

    this._commandDispatcher = new CommandDispatcher({
      registry,
      clock: { now: () => Date.now() },
      logger: this._logger,
      configuration: this._config,
      serviceProvider,
    });

    const healthRegistry = new HealthRegistry();
    healthRegistry.register(new InvestigationHealthCheck(this._projection), {
      types: [HealthCheckType.Diagnostic],
      priority: 0,
      critical: false,
      tags: [],
    });

    this._healthEvaluator = new HealthEvaluator({
      registry: healthRegistry,
      clock: new SystemClock(),
      logger: this._logger,
      configuration: this._config,
      idGenerator: { next: () => randomUUID() } satisfies EvaluationIdGenerator,
      timeoutProvider: { createAbortSignal: (ms) => AbortSignal.timeout(ms) } satisfies TimeoutProvider,
    });

    this._replayEngine = new ReplayEngine();
  }

  async createInvestigation(): Promise<InvestigationDescriptor> {
    this._logger.info('SDK: creating investigation');

    let invId: string;
    try {
      const result = await this._commandDispatcher.dispatch<Record<string, never>, InvestigationId>(
        { type: 'investigation.create', payload: {} },
      );
      invId = result.value as string;
    } catch (err) {
      throw new InvalidStateError(
        `Failed to create investigation: ${err instanceof Error ? err.message : String(err)}`,
        { cause: err },
      );
    }

    const inv = this._projection.getById(invId as InvestigationId);
    if (!inv) {
      throw new InvalidStateError('Investigation was created but not found in projection');
    }

    this._progress.recordFromInternalEvents(invId, ['investigation.created']);
    return this.toDescriptor(inv);
  }

  async submitEvidence(
    investigationId: string,
    evidence: EvidenceSubmission,
  ): Promise<EvidenceDescriptor> {
    this._logger.info(`SDK: submitting evidence to ${investigationId}`);

    const inv = this._projection.getById(investigationId as InvestigationId);
    if (!inv) {
      throw new InvestigationNotFoundError(investigationId);
    }

    try {
      await this._commandDispatcher.dispatch(
        {
          type: 'investigation.addEvidence',
          payload: {
            investigationId: investigationId as InvestigationId,
            source: evidence.source,
            content: evidence.content,
          },
        },
      );
    } catch (err) {
      throw new InvalidStateError(
        `Failed to add evidence: ${err instanceof Error ? err.message : String(err)}`,
        { cause: err },
      );
    }

    const updated = this._projection.getById(investigationId as InvestigationId);
    if (!updated) {
      throw new InvalidStateError('Investigation not found after evidence submission');
    }

    const addedEvidence = updated.evidence[updated.evidence.length - 1];
    if (!addedEvidence) {
      throw new InvalidStateError('Evidence was added but not found in projection');
    }

    this._progress.recordFromInternalEvents(investigationId, ['investigation.evidenceAdded']);

    return {
      id: addedEvidence.id,
      investigationId,
      source: addedEvidence.source,
      content: addedEvidence.content,
      timestamp: new Date(addedEvidence.timestamp).toISOString(),
    };
  }

  async startInvestigation(
    investigationId: string,
  ): Promise<ConclusionView> {
    this._logger.info(`SDK: starting investigation ${investigationId}`);

    const inv = this._projection.getById(investigationId as InvestigationId);
    if (!inv) {
      throw new InvestigationNotFoundError(investigationId);
    }

    if (inv.evidence.length === 0) {
      throw new InvalidStateError('Cannot run investigation with no evidence');
    }

    this._progress.record(investigationId, ProgressEventType.TimelineUpdated);

    try {
      await this._commandDispatcher.dispatch(
        {
          type: 'investigation.run',
          payload: { investigationId: investigationId as InvestigationId },
        },
      );
    } catch (err) {
      this._progress.record(investigationId, ProgressEventType.InvestigationFailed);
      throw new InvalidStateError(
        `Investigation failed: ${err instanceof Error ? err.message : String(err)}`,
        { cause: err },
      );
    }

    const completed = this._projection.getById(investigationId as InvestigationId);
    if (!completed || !completed.result) {
      throw new InvalidStateError('Investigation completed but no result available');
    }

    this._progress.recordFromInternalEvents(investigationId, [
      'investigation.started',
      'investigation.claimsGenerated',
      'investigation.completed',
    ]);

    return this.toConclusion(investigationId, completed.result);
  }

  async getStatus(investigationId: string): Promise<InvestigationDescriptor> {
    const inv = this._projection.getById(investigationId as InvestigationId);
    if (!inv) {
      throw new InvestigationNotFoundError(investigationId);
    }
    return this.toDescriptor(inv);
  }

  async getProgress(investigationId: string): Promise<readonly ProgressEvent[]> {
    return this._progress.getEvents(investigationId);
  }

  async getResult(investigationId: string): Promise<ConclusionView | null> {
    const inv = this._projection.getById(investigationId as InvestigationId);
    if (!inv) {
      throw new InvestigationNotFoundError(investigationId);
    }
    if (!inv.result) {
      return null;
    }
    return this.toConclusion(investigationId, inv.result);
  }

  async replayInvestigation(investigationId: string): Promise<ReplayResult> {
    this._logger.info(`SDK: replaying investigation ${investigationId}`);

    const original = this._projection.getById(investigationId as InvestigationId);
    if (!original) {
      throw new InvestigationNotFoundError(investigationId);
    }

    const freshProjection = new InvestigationProjection();
    const replaySource = new EventStoreReplaySource(this._eventStore);

    const replayResult = await this._replayEngine.replay(
      {
        reducerId: 'investigation-projection',
        reducerVersion: 1,
        initial: () => freshProjection,
        reduce: (state, event) => {
          state.apply(event);
          return state;
        },
      },
      replaySource,
    );

    const rebuilt = freshProjection.getById(investigationId as InvestigationId);

    let verified = false;
    let conclusion: ConclusionView;

    if (rebuilt && rebuilt.result) {
      const origSummary = original.result?.summary;
      const rebSummary = rebuilt.result.summary;
      const origConfidence = original.result?.confidence;
      const rebConfidence = rebuilt.result.confidence;
      verified = origSummary === rebSummary && origConfidence === rebConfidence;
      conclusion = this.toConclusion(investigationId, rebuilt.result);
    } else {
      conclusion = {
        investigationId,
        summary: original.result?.summary ?? 'No result',
        confidence: original.result?.confidence ?? 0,
        claims: [],
        citations: [],
        generatedAt: new Date().toISOString(),
        replayAvailable: true,
      };
    }

    return {
      investigationId,
      replayed: true,
      verified,
      totalEvents: replayResult.totalProcessed,
      result: conclusion,
    };
  }

  async cancelInvestigation(investigationId: string): Promise<void> {
    this._logger.info(`SDK: cancelling investigation ${investigationId}`);

    const inv = this._projection.getById(investigationId as InvestigationId);
    if (!inv) {
      this._progress.record(investigationId, ProgressEventType.InvestigationFailed);
      return;
    }

    const terminalStates = [InternalStatus.Completed, InternalStatus.Failed, InternalStatus.Cancelled];
    if (terminalStates.includes(inv.status)) {
      this._progress.record(investigationId, ProgressEventType.InvestigationFailed);
      return;
    }

    const payload: InvestigationCancelledPayload = {
      investigationId: investigationId as InvestigationId,
      cancelledAt: Date.now(),
    };

    const event = this._eventFactory.createEvent(
      INVESTIGATION_CANCELLED,
      payload,
      { source: 'watson-sdk' },
    );

    await this._eventStore.append(event);
    this._projection.apply(event);
    this._progress.record(investigationId, ProgressEventType.InvestigationFailed);
  }

  async health(): Promise<HealthResponse> {
    try {
      const snapshot = await this._healthEvaluator.evaluateLiveness();
      return {
        available: true,
        protocolVersion: PROTOCOL_VERSION,
        engineVersion: '1.1.0',
        replaySupported: true,
        ready: snapshot.status === HealthStatus.Healthy,
        status: snapshot.status,
      };
    } catch {
      return {
        available: false,
        protocolVersion: PROTOCOL_VERSION,
        engineVersion: '1.1.0',
        replaySupported: true,
        ready: false,
        status: HealthStatus.Unknown,
      };
    }
  }

  async advise(request: WatsonAdvisorRequest): Promise<WatsonAdvisorReport> {
    if (!request.contextId || request.contextId.trim().length === 0) {
      throw new InvalidStateError('contextId is required');
    }
    if (!request.ambiguity || request.ambiguity.trim().length === 0) {
      throw new InvalidStateError('ambiguity is required');
    }

    const consultationId = randomUUID();
    const requestedAt = Date.now();

    const report: WatsonAdvisorReport = {
      consultationId,
      contextId: request.contextId,
      recommendation: `Based on the ambiguity: "${request.ambiguity}", further analysis is recommended.`,
      reasoning: 'The Governor encountered an ambiguity that could not be resolved deterministically. Watson advises review of the context and evidence before proceeding.',
      confidence: 0.5,
      requestedAt,
      completedAt: Date.now(),
      replayAvailable: true,
    };

    const payload: AdvisorConsultedPayload = {
      consultationId,
      contextId: request.contextId,
      ambiguity: request.ambiguity,
      context: request.context,
      recommendation: report.recommendation,
      reasoning: report.reasoning,
      confidence: report.confidence,
      requestedAt: report.requestedAt,
      completedAt: report.completedAt,
    };

    const event = this._eventFactory.createEvent(
      ADVISOR_CONSULTED,
      payload,
      { source: 'watson-sdk' },
    );

    await this._eventStore.append(event);
    this._projection.apply(event);
    this._logger.info(`Advisor consultation recorded: ${consultationId} for context ${request.contextId}`);

    return report;
  }

  private toDescriptor(inv: Investigation): InvestigationDescriptor {
    return {
      id: inv.id as string,
      status: this.mapStatus(inv.status),
      createdAt: new Date(inv.createdAt).toISOString(),
      evidenceCount: inv.evidence.length,
      hasResult: inv.result != null,
    };
  }

  private toConclusion(
    investigationId: string,
    result: {
      summary: string;
      confidence: number;
      generatedAt: number;
      claims: readonly {
        id: string;
        text: string;
        status: string;
        confidence: number;
        supportingEvidence: readonly { evidenceId: string; offsetStart: number; offsetEnd: number }[];
      }[];
      citations: readonly { claimId: string; evidenceReference: { evidenceId: string; offsetStart: number; offsetEnd: number } }[];
    },
  ): ConclusionView {
    const claims: ClaimView[] = result.claims.map((c) => ({
      id: c.id,
      text: c.text,
      status: c.status as ClaimStatus,
      confidence: c.confidence,
      supportingEvidence: c.supportingEvidence.map((r) => ({
        evidenceId: r.evidenceId,
        offsetStart: r.offsetStart,
        offsetEnd: r.offsetEnd,
      })),
    }));

    const citations: CitationView[] = result.citations.map((c) => ({
      claimId: c.claimId,
      evidenceId: c.evidenceReference.evidenceId,
      offsetStart: c.evidenceReference.offsetStart,
      offsetEnd: c.evidenceReference.offsetEnd,
    }));

    return {
      investigationId,
      summary: result.summary,
      confidence: result.confidence,
      claims,
      citations,
      generatedAt: new Date(result.generatedAt).toISOString(),
      replayAvailable: true,
    };
  }

  private mapStatus(s: InternalStatus): InvestigationStatus {
    switch (s) {
      case InternalStatus.Created: return InvestigationStatus.Created;
      case InternalStatus.Ready: return InvestigationStatus.Ready;
      case InternalStatus.Running: return InvestigationStatus.Running;
      case InternalStatus.Completed: return InvestigationStatus.Completed;
      case InternalStatus.Failed: return InvestigationStatus.Failed;
      case InternalStatus.Cancelled: return InvestigationStatus.Cancelled;
    }
  }
}
