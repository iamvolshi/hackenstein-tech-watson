import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  healthy,
} from '../src/index.js';
import {
  createDefaultEvaluatorOptions,
} from './helpers.js';

describe('ordering', () => {
  it('executes higher priority checks first', async () => {
    const registry = new HealthRegistry();
    const order: string[] = [];

    registry.register({
      id: 'low', name: 'Low',
      async execute() { order.push('low'); return healthy('low'); },
    }, { types: [HealthCheckType.Readiness], priority: 0 });

    registry.register({
      id: 'high', name: 'High',
      async execute() { order.push('high'); return healthy('high'); },
    }, { types: [HealthCheckType.Readiness], priority: 100 });

    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    await evaluator.evaluateReadiness();
    expect(order).toEqual(['high', 'low']);
  });

  it('preserves registration order for equal priority', async () => {
    const registry = new HealthRegistry();
    const order: string[] = [];

    registry.register({
      id: 'first', name: 'First',
      async execute() { order.push('first'); return healthy('first'); },
    }, { types: [HealthCheckType.Readiness] });

    registry.register({
      id: 'second', name: 'Second',
      async execute() { order.push('second'); return healthy('second'); },
    }, { types: [HealthCheckType.Readiness] });

    registry.register({
      id: 'third', name: 'Third',
      async execute() { order.push('third'); return healthy('third'); },
    }, { types: [HealthCheckType.Readiness] });

    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    await evaluator.evaluateReadiness();
    expect(order).toEqual(['first', 'second', 'third']);
  });
});
