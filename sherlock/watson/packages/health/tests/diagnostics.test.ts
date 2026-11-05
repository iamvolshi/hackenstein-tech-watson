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

describe('diagnostics', () => {
  it('report contains snapshot', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('a', healthy('a')), {
      types: [HealthCheckType.Liveness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const report = await evaluator.evaluateDiagnostics();
    expect(report.snapshot).toBeDefined();
    expect(report.snapshot.evaluationId).toBeDefined();
  });

  it('report contains registration metadata', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('db', healthy('db')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const report = await evaluator.evaluateDiagnostics();
    const component = report.components[0];
    expect(component).toBeDefined();
    expect(component.checkId).toBe('db');
    expect(component.name).toBe('db');
  });

  it('tags are preserved in diagnostics', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('cache', healthy('cache')), {
      types: [HealthCheckType.Readiness],
      tags: ['storage', 'core'],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const report = await evaluator.evaluateDiagnostics();
    expect(report.components[0]?.tags).toContain('storage');
    expect(report.components[0]?.tags).toContain('core');
  });

  it('critical flag is preserved', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('essential', healthy('essential')), {
      types: [HealthCheckType.Readiness],
      critical: true,
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const report = await evaluator.evaluateDiagnostics();
    expect(report.components[0]?.critical).toBe(true);
  });

  it('types are preserved', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('svc', healthy('svc')), {
      types: [HealthCheckType.Liveness, HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const report = await evaluator.evaluateDiagnostics();
    expect(report.components[0]?.types).toContain(HealthCheckType.Liveness);
    expect(report.components[0]?.types).toContain(HealthCheckType.Readiness);
  });

  it('component order matches execution order', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('second', healthy('second')), {
      types: [HealthCheckType.Readiness],
      priority: 0,
    });
    registry.register(createCheck('first', healthy('first')), {
      types: [HealthCheckType.Readiness],
      priority: 100,
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const report = await evaluator.evaluateDiagnostics();
    expect(report.components[0]?.checkId).toBe('first');
    expect(report.components[1]?.checkId).toBe('second');
  });
});
