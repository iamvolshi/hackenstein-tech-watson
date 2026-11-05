import { EventFactory } from '@archetron/watson-events';
import { InMemoryEventStore } from '@archetron/watson-persistence';
import { InvestigationProjection, INVESTIGATION_CREATED, EVIDENCE_ADDED } from '../src/index.js';
import { createInvestigationId } from '../src/index.js';

describe('persistence', () => {
  it('events are stored in correct order', async () => {
    const store = new InMemoryEventStore();
    const factory = new EventFactory();
    const id = createInvestigationId();

    const event1 = factory.createEvent(INVESTIGATION_CREATED, {
      investigationId: id, createdAt: Date.now(),
    }, { source: 'test' });
    await store.append(event1);

    const event2 = factory.createEvent(EVIDENCE_ADDED, {
      investigationId: id,
      evidence: { id: 'e1', investigationId: id, source: 'test', content: 'evidence', timestamp: Date.now() },
    }, { source: 'test' });
    await store.append(event2);

    const all = await store.loadAll();
    expect(all).toHaveLength(2);
    expect(all[0]!.metadata.type).toBe(INVESTIGATION_CREATED);
    expect(all[1]!.metadata.type).toBe(EVIDENCE_ADDED);
  });

  it('rebuilt projection matches original after replay', async () => {
    const store = new InMemoryEventStore();
    const factory = new EventFactory();
    const projection = new InvestigationProjection();
    const id = createInvestigationId();

    const event1 = factory.createEvent(INVESTIGATION_CREATED, {
      investigationId: id, createdAt: Date.now(),
    }, { source: 'test' });
    await store.append(event1);
    projection.apply(event1);

    const event2 = factory.createEvent(EVIDENCE_ADDED, {
      investigationId: id,
      evidence: { id: 'e1', investigationId: id, source: 'test', content: 'I saw Bob.', timestamp: Date.now() },
    }, { source: 'test' });
    await store.append(event2);
    projection.apply(event2);

    const original = projection.getById(id)!;

    const rebuilt = new InvestigationProjection();
    const all = await store.loadAll();
    rebuilt.rebuild(all);

    const rebuiltInv = rebuilt.getById(id)!;
    expect(rebuiltInv.status).toBe(original.status);
    expect(rebuiltInv.evidence).toHaveLength(original.evidence.length);
    expect(rebuiltInv.evidence[0]!.content).toBe(original.evidence[0]!.content);
  });
});
