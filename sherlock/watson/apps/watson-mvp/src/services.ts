import type { Logger } from '@archetron/watson-logging';
import type { EventStore } from '@archetron/watson-events';
import { EventFactory } from '@archetron/watson-events';
import { InMemoryEventStore } from '@archetron/watson-persistence';
import { CommandRegistry, CommandDispatcher } from '@archetron/watson-commands';
import type { ServiceProvider } from '@archetron/watson-container';
import { SystemClock } from '@archetron/watson-scheduler';
import { HealthCheckType } from '@archetron/watson-health';
import {
  InvestigationProjection,
  CreateInvestigationHandler,
  AddEvidenceHandler,
  RunInvestigationHandler,
  EvidenceAnalyzer,
  InvestigationHealthCheck,
} from '@archetron/watson-investigations';
import { HealthRegistry, HealthEvaluator } from '@archetron/watson-health';
import type { TimeoutProvider, EvaluationIdGenerator } from '@archetron/watson-health';
import { ReplayEngine, EventStoreReplaySource } from '@archetron/watson-replay';

export interface Services {
  readonly logger: Logger;
  readonly config: Readonly<Record<string, unknown>>;
  readonly eventStore: EventStore;
  readonly eventFactory: EventFactory;
  readonly projection: InvestigationProjection;
  readonly analyzer: EvidenceAnalyzer;
  readonly commandRegistry: CommandRegistry;
  readonly commandDispatcher: CommandDispatcher;
  readonly healthRegistry: HealthRegistry;
  readonly healthEvaluator: HealthEvaluator;
  readonly replayEngine: ReplayEngine;
  readonly replaySource: EventStoreReplaySource;
}

export function buildServices(logger: Logger, config: Readonly<Record<string, unknown>>): Services {
  const eventStore = new InMemoryEventStore();
  const eventFactory = new EventFactory();
  const projection = new InvestigationProjection();
  const analyzer = new EvidenceAnalyzer();

  const createHandler = new CreateInvestigationHandler(eventFactory, eventStore, projection);
  const addEvidenceHandler = new AddEvidenceHandler(eventFactory, eventStore, projection);
  const runHandler = new RunInvestigationHandler(eventFactory, eventStore, projection, analyzer);

  const commandRegistry = new CommandRegistry();
  commandRegistry.register('investigation.create', createHandler);
  commandRegistry.register('investigation.addEvidence', addEvidenceHandler);
  commandRegistry.register('investigation.run', runHandler);

  const serviceProvider: ServiceProvider = {
    resolve: () => { throw new Error('not implemented'); },
  };

  const commandDispatcher = new CommandDispatcher({
    registry: commandRegistry,
    clock: { now: () => Date.now() },
    logger,
    configuration: config,
    serviceProvider,
  });

  const healthRegistry = new HealthRegistry();
  healthRegistry.register(new InvestigationHealthCheck(projection), {
    types: [HealthCheckType.Diagnostic],
    priority: 0,
    critical: false,
    tags: [],
  });

  const healthEvaluator = new HealthEvaluator({
    registry: healthRegistry,
    clock: new SystemClock(),
    logger,
    configuration: config,
    idGenerator: { next: () => crypto.randomUUID() } satisfies EvaluationIdGenerator,
    timeoutProvider: { createAbortSignal: (ms) => AbortSignal.timeout(ms) } satisfies TimeoutProvider,
  });

  const replayEngine = new ReplayEngine();
  const replaySource = new EventStoreReplaySource(eventStore);

  return {
    logger,
    config,
    eventStore,
    eventFactory,
    projection,
    analyzer,
    commandRegistry,
    commandDispatcher,
    healthRegistry,
    healthEvaluator,
    replayEngine,
    replaySource,
  };
}
