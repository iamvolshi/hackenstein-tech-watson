import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  healthy,
} from '../src/index.js';
import {
  createCheck,
  createDefaultEvaluatorOptions,
} from './helpers.js';

describe('immutability', () => {
  it('snapshot is frozen', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(Object.isFrozen(snapshot)).toBe(true);
  });

  it('checks array is frozen', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(Object.isFrozen(snapshot.checks)).toBe(true);
  });

  it('check result is frozen', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(Object.isFrozen(snapshot.checks[0])).toBe(true);
  });
});
