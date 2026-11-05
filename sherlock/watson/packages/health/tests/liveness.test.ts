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

describe('liveness', () => {
  it('returns healthy when all liveness checks pass', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('live1', healthy('live1')), {
      types: [HealthCheckType.Liveness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateLiveness();
    expect(snapshot.status).toBe(HealthStatus.Healthy);
  });

  it('returns degraded when liveness check is degraded', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('live1', degraded('live1', 'slow')), {
      types: [HealthCheckType.Liveness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateLiveness();
    expect(snapshot.status).toBe(HealthStatus.Degraded);
  });

  it('returns unhealthy when liveness check is unhealthy', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('live1', unhealthy('live1', 'fail')), {
      types: [HealthCheckType.Liveness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateLiveness();
    expect(snapshot.status).toBe(HealthStatus.Unhealthy);
  });

  it('only executes liveness-type checks', async () => {
    const registry = new HealthRegistry();
    const executed: string[] = [];
    registry.register({
      id: 'live', name: 'Live',
      async execute() { executed.push('live'); return healthy('live'); },
    }, { types: [HealthCheckType.Liveness] });
    registry.register({
      id: 'ready', name: 'Ready',
      async execute() { executed.push('ready'); return healthy('ready'); },
    }, { types: [HealthCheckType.Readiness] });

    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    await evaluator.evaluateLiveness();
    expect(executed).toEqual(['live']);
  });

  it('returns unknown when no liveness checks registered', async () => {
    const registry = new HealthRegistry();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateLiveness();
    expect(snapshot.status).toBe(HealthStatus.Unknown);
    expect(snapshot.summary.total).toBe(0);
  });
});
