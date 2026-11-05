import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  HealthStatus,
  healthy,
} from '../src/index.js';
import {
  createDefaultEvaluatorOptions,
} from './helpers.js';

describe('failure isolation', () => {
  it('one check throwing becomes unhealthy result', async () => {
    const registry = new HealthRegistry();
    registry.register({
      id: 'throws', name: 'Throws',
      async execute() {
        throw new Error('connection refused');
      },
    }, { types: [HealthCheckType.Readiness] });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Unhealthy);
    expect(snapshot.checks[0]?.message).toBe('Health check execution failed.');
  });

  it('remaining checks continue after one throws', async () => {
    const registry = new HealthRegistry();
    const executed: string[] = [];
    registry.register({
      id: 'throws', name: 'Throws',
      async execute() {
        executed.push('throws');
        throw new Error('fail');
      },
    }, { types: [HealthCheckType.Readiness] });
    registry.register({
      id: 'ok', name: 'Ok',
      async execute() { executed.push('ok'); return healthy('ok'); },
    }, { types: [HealthCheckType.Readiness] });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(executed).toEqual(['throws', 'ok']);
    expect(snapshot.checks).toHaveLength(2);
  });

  it('error name is preserved safely in details', async () => {
    const registry = new HealthRegistry();
    registry.register({
      id: 'throws', name: 'Throws',
      async execute() {
        throw new Error('db fail');
      },
    }, { types: [HealthCheckType.Readiness] });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.checks[0]?.details?.errorName).toBe('Error');
  });
});
