import {
  HealthRegistry,
  HealthEvaluator,
  HealthCheckType,
  HealthStatus,
  healthy,
} from '../src/index.js';
import {
  hangingCheck,
  createCheck,
  createDefaultEvaluatorOptions,
  FakeTimeoutProvider,
} from './helpers.js';

describe('timeout', () => {
  it('check completing before timeout returns normal result', async () => {
    const registry = new HealthRegistry();
    registry.register(createCheck('fast', healthy('fast')), {
      types: [HealthCheckType.Readiness],
    });
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions(),
      registry,
    });

    const snapshot = await evaluator.evaluateReadiness();
    expect(snapshot.status).toBe(HealthStatus.Healthy);
  });

  it('check timeout returns unhealthy', async () => {
    const registry = new HealthRegistry();
    registry.register(hangingCheck('hang'), {
      types: [HealthCheckType.Readiness],
      timeoutMs: 1,
    });
    const timeoutProvider = new FakeTimeoutProvider();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions({ timeoutProvider }),
      registry,
    });

    const evalPromise = evaluator.evaluateReadiness();
    timeoutProvider.fireTimeouts();
    const snapshot = await evalPromise;

    expect(snapshot.status).toBe(HealthStatus.Unhealthy);
    expect(snapshot.checks[0]?.message).toBe('Health check timed out.');
  });

  it('remaining checks continue after one times out', async () => {
    const registry = new HealthRegistry();
    const executed: string[] = [];
    registry.register({
      id: 'hang', name: 'Hang',
      async execute() {
        executed.push('hang');
        return new Promise<never>(() => {}); // never resolves
      },
    }, { types: [HealthCheckType.Readiness], timeoutMs: 1 });
    registry.register({
      id: 'ok', name: 'Ok',
      async execute() { executed.push('ok'); return healthy('ok'); },
    }, { types: [HealthCheckType.Readiness] });

    const timeoutProvider = new FakeTimeoutProvider();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions({ timeoutProvider }),
      registry,
    });

    const evalPromise = evaluator.evaluateReadiness();
    timeoutProvider.fireTimeouts();
    const snapshot = await evalPromise;

    expect(executed).toEqual(['hang', 'ok']);
    expect(snapshot.checks).toHaveLength(2);
  });

  it('registration timeoutMs overrides default', async () => {
    const registry = new HealthRegistry();
    registry.register(hangingCheck('hang'), {
      types: [HealthCheckType.Readiness],
      timeoutMs: 50,
    });
    const timeoutProvider = new FakeTimeoutProvider();
    const evaluator = new HealthEvaluator({
      ...createDefaultEvaluatorOptions({
        timeoutProvider,
        options: { defaultTimeoutMs: 99999 },
      }),
      registry,
    });

    const evalPromise = evaluator.evaluateReadiness();
    timeoutProvider.fireTimeouts();
    const snapshot = await evalPromise;

    expect(snapshot.checks[0]?.details).toBeDefined();
  });
});
