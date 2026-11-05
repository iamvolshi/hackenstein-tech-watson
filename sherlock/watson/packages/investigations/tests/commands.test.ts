import { CommandDispatcher, CommandRegistry } from '@archetron/watson-commands';
import { EventFactory } from '@archetron/watson-events';
import { InMemoryEventStore } from '@archetron/watson-persistence';
import { NoopLogger } from '@archetron/watson-logging';
import {
  InvestigationProjection,
  CreateInvestigationHandler,
  AddEvidenceHandler,
  RunInvestigationHandler,
  EvidenceAnalyzer,
} from '../src/index.js';

class TestClock {
  now(): number { return 1000; }
}

describe('commands', () => {
  it('handlers execute and events are emitted', async () => {
    const eventFactory = new EventFactory();
    const eventStore = new InMemoryEventStore();
    const projection = new InvestigationProjection();
    const analyzer = new EvidenceAnalyzer();

    const createHandler = new CreateInvestigationHandler(eventFactory, eventStore, projection);
    const addHandler = new AddEvidenceHandler(eventFactory, eventStore, projection);
    const runHandler = new RunInvestigationHandler(eventFactory, eventStore, projection, analyzer);

    const registry = new CommandRegistry();
    registry.register('investigation.create', createHandler);
    registry.register('investigation.addEvidence', addHandler);
    registry.register('investigation.run', runHandler);

    const dispatcher = new CommandDispatcher({
      registry,
      clock: new TestClock(),
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: { resolve: () => { throw new Error('not implemented'); } },
    });

    const createResult = await dispatcher.dispatch<Record<string, never>, string>(
      { type: 'investigation.create', payload: {} },
    );
    expect(createResult.success).toBe(true);

    await dispatcher.dispatch(
      { type: 'investigation.addEvidence', payload: { investigationId: createResult.value as never, source: 'witness', content: 'I saw Bob.' } },
    );

    const runResult = await dispatcher.dispatch(
      { type: 'investigation.run', payload: { investigationId: createResult.value as never } },
    );
    expect(runResult.success).toBe(true);
    expect(runResult.value.claims).toBeDefined();
  });
});
