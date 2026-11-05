import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  healthy,
  degraded,
} from '../src/index.js';
import {
  createCheck,
  SeqIdGenerator,
  FakeTimeoutProvider,
} from './helpers.js';
import { FakeClock } from '@archetron/watson-scheduler';
import { NoopLogger } from '@archetron/watson-logging';

function buildEvaluator() {
  const clock = new FakeClock(new Date(1000));
  const registry = new HealthRegistry();
  registry.register(createCheck('a', healthy('a')), {
    types: [HealthCheckType.Readiness],
    priority: 10,
  });
  registry.register(createCheck('b', degraded('b', 'slow')), {
    types: [HealthCheckType.Readiness],
    priority: 5,
  });
  registry.register(createCheck('c', healthy('c')), {
    types: [HealthCheckType.Readiness],
    priority: 5,
  });
  return {
    evaluator: new HealthEvaluator({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      idGenerator: new SeqIdGenerator(),
      timeoutProvider: new FakeTimeoutProvider(),
    }),
    registry,
    clock,
  };
}

describe('determinism', () => {
  it('identical runs produce identical order and status', async () => {
    const results: Array<{ order: string[]; status: string; total: number }> = [];

    for (let i = 0; i < 5; i++) {
      const { evaluator } = buildEvaluator();
      const snapshot = await evaluator.evaluateReadiness();
      results.push({
        order: snapshot.checks.map((c) => c.checkId),
        status: snapshot.status,
        total: snapshot.summary.total,
      });
    }

    for (let i = 1; i < results.length; i++) {
      expect(results[i]).toEqual(results[0]);
    }
  });

  it('identical diagnostic runs produce identical components', async () => {
    const reports: Array<{ componentOrder: string[] }> = [];

    for (let i = 0; i < 5; i++) {
      const { evaluator } = buildEvaluator();
      const report = await evaluator.evaluateDiagnostics();
      reports.push({
        componentOrder: report.components.map((c) => c.checkId),
      });
    }

    for (let i = 1; i < reports.length; i++) {
      expect(reports[i]).toEqual(reports[0]);
    }
  });
});
