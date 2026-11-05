import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  HealthStatus,
  healthy,
  degraded,
  unhealthy,
  unknownResult,
} from '../src/index.js';
import {
  createCheck,
  createDefaultEvaluatorOptions,
} from './helpers.js';

describe('aggregation', () => {
  it('all healthy returns healthy', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('b', healthy('b')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Healthy);
  });

  it('one degraded returns degraded', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('b', degraded('b', 'slow')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Degraded);
  });

  it('one unhealthy returns unhealthy', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('b', unhealthy('b', 'fail')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Unhealthy);
  });

  it('one unknown returns degraded (unknownIsUnhealthy=false)', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('b', unknownResult('b')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions({
        options: { unknownIsUnhealthy: false },
      }),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Degraded);
  });

  it('only unknown returns unknown (unknownIsUnhealthy=false)', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', unknownResult('a')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions({
        options: { unknownIsUnhealthy: false },
      }),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Unknown);
  });

  it('critical degraded returns degraded', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('critical', degraded('critical', 'slow')), {
      types: [HealthCheckType.Readiness],
      critical: true,
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Degraded);
  });

  it('critical unhealthy returns unhealthy', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('critical', unhealthy('critical', 'fail')), {
      types: [HealthCheckType.Readiness],
      critical: true,
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Unhealthy);
  });

  it('counts are accurate', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('h1', healthy('h1')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('h2', healthy('h2')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('d1', degraded('d1', 'slow')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('u1', unhealthy('u1', 'fail')), {
      types: [HealthCheckType.Readiness],
    });
    registry.register(createCheck('u2', unhealthy('u2', 'fail')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.summary.total).toBe(5);
    expect(snapshot.summary.healthy).toBe(2);
    expect(snapshot.summary.degraded).toBe(1);
    expect(snapshot.summary.unhealthy).toBe(2);
    expect(snapshot.summary.unknown).toBe(0);
  });
});
