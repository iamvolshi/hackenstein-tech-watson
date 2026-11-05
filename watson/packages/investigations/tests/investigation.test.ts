import { EventFactory } from '@archetron/watson-events';
import { InMemoryEventStore } from '@archetron/watson-persistence';
import { NoopLogger } from '@archetron/watson-logging';
import {
  InvestigationProjection,
  CreateInvestigationHandler,
  AddEvidenceHandler,
  RunInvestigationHandler,
  EvidenceAnalyzer,
  InvestigationStatus,
  INVESTIGATION_CANCELLED,
  INVESTIGATION_CREATED,
  type InvestigationCancelledPayload,
} from '../src/index.js';
import { createInvestigationId } from '../src/investigation-id.js';
import { createClaimId } from '../src/claim-id.js';

describe('investigation', () => {
  it('full flow: create, add evidence, run, complete', async () => {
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
    expect(invId).toBeDefined();

    let inv = projection.getById(invId)!;
    expect(inv.status).toBe(InvestigationStatus.Created);

    await addHandler.handle(
      { type: 'investigation.addEvidence', payload: { investigationId: invId, source: 'witness', content: 'I saw Bob.' } },
      context,
    );
    await addHandler.handle(
      { type: 'investigation.addEvidence', payload: { investigationId: invId, source: 'witness', content: 'He carried a backpack.' } },
      context,
    );

    inv = projection.getById(invId)!;
    expect(inv.status).toBe(InvestigationStatus.Ready);
    expect(inv.evidence).toHaveLength(2);

    const result = await runHandler.handle(
      { type: 'investigation.run', payload: { investigationId: invId } },
      context,
    );

    inv = projection.getById(invId)!;
    expect(inv.status).toBe(InvestigationStatus.Completed);
    expect(inv.result).toBeDefined();
    expect(result.summary).toContain('Bob');
    expect(result.confidence).toBeGreaterThan(0);
    expect(result.claims).toBeDefined();
    expect(result.claims.length).toBe(2);
    expect(result.citations).toBeDefined();
    expect(result.citations.length).toBe(2);
  });

  it('evidence IDs are deterministic for same input', async () => {
    const eventFactory = new EventFactory();
    const eventStore = new InMemoryEventStore();
    const projection = new InvestigationProjection();
    const addHandler = new AddEvidenceHandler(eventFactory, eventStore, projection);

    const context = {
      commandId: 'cmd-1',
      correlationId: 'corr-1',
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: { resolve: () => { throw new Error('not implemented'); } },
    };

    const invId = createInvestigationId();
    const initEvent = eventFactory.createEvent(
      INVESTIGATION_CREATED,
      { investigationId: invId, createdAt: Date.now() },
      { source: 'test' },
    );
    projection.apply(initEvent);

    const ev1 = await addHandler.handle(
      { type: 'investigation.addEvidence', payload: { investigationId: invId, source: 'witness', content: 'I saw Bob.' } },
      context,
    );

    const eventStore2 = new InMemoryEventStore();
    const projection2 = new InvestigationProjection();
    const addHandler2 = new AddEvidenceHandler(eventFactory, eventStore2, projection2);
    projection2.apply(initEvent);

    const ev2 = await addHandler2.handle(
      { type: 'investigation.addEvidence', payload: { investigationId: invId, source: 'witness', content: 'I saw Bob.' } },
      context,
    );

    expect(ev1.id).toBe(ev2.id);
  });

  it('claim IDs are deterministic for same evidence', () => {
    const id1 = createClaimId({ evidenceId: 'ev_abc123', text: 'Bob was here', ordinal: 0 });
    const id2 = createClaimId({ evidenceId: 'ev_abc123', text: 'Bob was here', ordinal: 0 });
    expect(id1).toBe(id2);
  });

  it('claim IDs differ for different input', () => {
    const id1 = createClaimId({ evidenceId: 'ev_abc123', text: 'Bob was here', ordinal: 0 });
    const id2 = createClaimId({ evidenceId: 'ev_abc123', text: 'Bob was here', ordinal: 1 });
    expect(id1).not.toBe(id2);
  });

  it('cancellation transitions to failed state', async () => {
    const eventFactory = new EventFactory();
    const eventStore = new InMemoryEventStore();
    const projection = new InvestigationProjection();

    const createHandler = new CreateInvestigationHandler(eventFactory, eventStore, projection);
    const addHandler = new AddEvidenceHandler(eventFactory, eventStore, projection);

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

    let inv = projection.getById(invId)!;
    expect(inv.status).toBe(InvestigationStatus.Ready);

    const cancelledPayload: InvestigationCancelledPayload = {
      investigationId: invId,
      cancelledAt: Date.now(),
    };
    const cancelEvent = eventFactory.createEvent(INVESTIGATION_CANCELLED, cancelledPayload, { source: 'test' });
    await eventStore.append(cancelEvent);
    projection.apply(cancelEvent);

    inv = projection.getById(invId)!;
    expect(inv.status).toBe(InvestigationStatus.Cancelled);
  });
});
