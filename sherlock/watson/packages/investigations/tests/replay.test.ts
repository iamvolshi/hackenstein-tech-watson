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

describe('replay', () => {
  it('rebuilds identical projection with claims and citations', async () => {
    const eventFactory = new EventFactory();
    const eventStore = new InMemoryEventStore();
    const projection = new InvestigationProjection();
    const analyzer = new EvidenceAnalyzer();

    const createHandler = new CreateInvestigationHandler(eventFactory, eventStore, projection);
    const addHandler = new AddEvidenceHandler(eventFactory, eventStore, projection);
    const runHandler = new RunInvestigationHandler(eventFactory, eventStore, projection, analyzer);

    const context = {
      commandId: 'cmd-1',
      correlationId: 'corr-1',
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: { resolve: () => { throw new Error('not implemented'); } },
    };

    const invId = await createHandler.handle(
      { type: 'investigation.create', payload: {} },
      context,
    );
    await addHandler.handle(
      { type: 'investigation.addEvidence', payload: { investigationId: invId, source: 'witness', content: 'I saw Bob.' } },
      context,
    );
    await addHandler.handle(
      { type: 'investigation.addEvidence', payload: { investigationId: invId, source: 'witness', content: 'He carried a backpack.' } },
      context,
    );
    await runHandler.handle(
      { type: 'investigation.run', payload: { investigationId: invId } },
      context,
    );

    const original = projection.getById(invId)!;

    const rebuiltProjection = new InvestigationProjection();
    const events = await eventStore.loadAll();
    rebuiltProjection.rebuild(events);

    const rebuilt = rebuiltProjection.getById(invId)!;

    expect(rebuilt.id).toBe(original.id);
    expect(rebuilt.status).toBe(original.status);
    expect(rebuilt.createdAt).toBe(original.createdAt);
    expect(rebuilt.evidence).toHaveLength(original.evidence.length);
    expect(rebuilt.evidence[0]!.content).toBe(original.evidence[0]!.content);
    expect(rebuilt.evidence[1]!.content).toBe(original.evidence[1]!.content);

    expect(rebuilt.result?.summary).toBe(original.result?.summary);
    expect(rebuilt.result?.confidence).toBe(original.result?.confidence);
    expect(rebuilt.result?.claims).toEqual(original.result?.claims);
    expect(rebuilt.result?.citations).toEqual(original.result?.citations);
  });
});
