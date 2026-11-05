import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  HealthEvaluatorDisposedError,
  HealthRegistryDisposedError,
  healthy,
} from '../src/index.js';
import {
  createCheck,
  createDefaultEvaluatorOptions,
} from './helpers.js';

describe('lifecycle', () => {
  it('evaluator starts active', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBeDefined();
  });

  it('rejects evaluate after dispose', async () => {
    const registry = new HealthRegistry();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    evaluator.dispose();
    await expect(evaluator.evaluateReadiness()).rejects.toThrow(
      HealthEvaluatorDisposedError,
    );
  });

  it('double dispose is safe', () => {
    const registry = new HealthRegistry();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    evaluator.dispose();
    expect(() => evaluator.dispose()).not.toThrow();
  });

  it('evaluator dispose does not dispose registry', () => {
    const registry = new HealthRegistry();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Readiness],
    });
    evaluator.dispose();
    expect(registry.disposed).toBe(false);
    expect(registry.count).toBe(1);
  });

  it('evaluating with disposed registry throws', async () => {
    const registry = new HealthRegistry();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    registry.dispose();
    await expect(evaluator.evaluateReadiness()).rejects.toThrow(
      HealthRegistryDisposedError,
    );
  });
});
