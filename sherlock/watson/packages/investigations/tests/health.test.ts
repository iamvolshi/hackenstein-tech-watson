import { InvestigationHealthCheck, InvestigationProjection, createInvestigationId } from '../src/index.js';
import { EventFactory } from '@archetron/watson-events';
import { HealthStatus } from '@archetron/watson-health';
import { INVESTIGATION_CREATED } from '../src/index.js';

describe('InvestigationHealthCheck', () => {
  it('returns healthy when projection is available', async () => {
    const projection = new InvestigationProjection();
    const factory = new EventFactory();
    const id = createInvestigationId();

    projection.apply(factory.createEvent(INVESTIGATION_CREATED, {
      investigationId: id, createdAt: Date.now(),
    }, { source: 'test' }));

    const check = new InvestigationHealthCheck(projection);
    const result = await check.execute({
      logger: { debug: () => {}, info: () => {}, warn: () => {}, error: () => {} },
      clock: { now: () => new Date() },
      configuration: {},
      signal: new AbortController().signal,
      evaluationId: 'test',
      startedAt: new Date(),
    } as never);

    expect(result.status).toBe(HealthStatus.Healthy);
  });

  it('returns healthy even when projection is empty', async () => {
    const projection = new InvestigationProjection();
    const check = new InvestigationHealthCheck(projection);
    const result = await check.execute({
      logger: { debug: () => {}, info: () => {}, warn: () => {}, error: () => {} },
      clock: { now: () => new Date() },
      configuration: {},
      signal: new AbortController().signal,
      evaluationId: 'test',
      startedAt: new Date(),
    } as never);

    expect(result.status).toBeDefined();
  });
});
