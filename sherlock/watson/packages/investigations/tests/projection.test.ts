import { EventFactory } from '@archetron/watson-events';
import { InvestigationProjection } from '../src/index.js';
import { INVESTIGATION_CREATED, EVIDENCE_ADDED } from '../src/index.js';
import { createInvestigationId, InvestigationStatus } from '../src/index.js';

describe('InvestigationProjection', () => {
  it('creates investigation on InvestigationCreated event', () => {
    const factory = new EventFactory();
    const projection = new InvestigationProjection();
    const id = createInvestigationId();

    const event = factory.createEvent(INVESTIGATION_CREATED, {
      investigationId: id,
      createdAt: Date.now(),
    }, { source: 'test' });
    projection.apply(event);

    const inv = projection.getById(id);
    expect(inv).toBeDefined();
    expect(inv!.status).toBe(InvestigationStatus.Created);
  });

  it('adds evidence on EvidenceAdded event', () => {
    const factory = new EventFactory();
    const projection = new InvestigationProjection();
    const id = createInvestigationId();

    projection.apply(factory.createEvent(INVESTIGATION_CREATED, {
      investigationId: id, createdAt: Date.now(),
    }, { source: 'test' }));

    projection.apply(factory.createEvent(EVIDENCE_ADDED, {
      investigationId: id,
      evidence: { id: 'e1', investigationId: id, source: 'test', content: 'evidence', timestamp: Date.now() },
    }, { source: 'test' }));

    const inv = projection.getById(id);
    expect(inv!.evidence).toHaveLength(1);
    expect(inv!.status).toBe(InvestigationStatus.Ready);
  });

  it('looks up investigation by id', () => {
    const factory = new EventFactory();
    const projection = new InvestigationProjection();
    const id = createInvestigationId();

    projection.apply(factory.createEvent(INVESTIGATION_CREATED, {
      investigationId: id, createdAt: Date.now(),
    }, { source: 'test' }));

    expect(projection.getById(id)).toBeDefined();
    expect(projection.getById('nonexistent' as never)).toBeUndefined();
  });
});
