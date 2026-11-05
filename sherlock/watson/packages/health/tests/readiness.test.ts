import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  HealthStatus,
  healthy,
  degraded,
  unhealthy,
} from '../src/index.js';
import {
  createCheck,
  createDefaultEvaluatorOptions,
} from './helpers.js';

describe('readiness', () => {
  it('returns healthy when all readiness checks pass', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('ready1', healthy('ready1')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Healthy);
  });

  it('returns degraded when readiness check is degraded', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('ready1', degraded('ready1', 'slow')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Degraded);
  });

  it('returns unhealthy when readiness check is unhealthy', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('ready1', unhealthy('ready1', 'fail')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Unhealthy);
  });

  it('only executes readiness-type checks', async () => {
    const registry = new HealthRegistry();
    const executed: string[] = [];
    registry.register({
      id: 'ready', name: 'Ready',
      async execute() { executed.push('ready'); return healthy('ready'); },
    }, { types: [HealthCheckType.Readiness] });
    registry.register({
      id: 'live', name: 'Live',
      async execute() { executed.push('live'); return healthy('live'); },
    }, { types: [HealthCheckType.Liveness] });

    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    await evaluator.evaluateReadiness();
    expect(executed).toEqual(['ready']);
  });

  it('returns unknown when no readiness checks registered', async () => {
    const registry = new HealthRegistry();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Unknown);
    expect(snapshot.summary.total).toBe(0);
  });
});
