import type {
  HealthCheck,
  HealthCheckContext,
  HealthCheckResult,
  TimeoutProvider,
  EvaluationIdGenerator,
} from '../src/index.js';
import { unhealthy } from '../src/index.js';
import { FakeClock } from '@archetron/watson-scheduler';
import { NoopLogger } from '@archetron/watson-logging';

export class FakeTimeoutProvider implements TimeoutProvider {
  private _controllers: AbortController[] = [];

  createAbortSignal(timeoutMs: number): AbortSignal {
    const controller = new AbortController();
    this._controllers.push(controller);
    if (timeoutMs <= 0) {
      controller.abort();
    }
    return controller.signal;
  }

  fireTimeouts(): void {
    for (const c of this._controllers) {
      if (!c.signal.aborted) {
        c.abort();
      }
    }
    this._controllers = [];
  }

  reset(): void {
    this._controllers = [];
  }
}

export class SeqIdGenerator implements EvaluationIdGenerator {
  private _next = 1;
  next(): string { return `eval-${this._next++}`; }
}

export function createCheck(
  id: string,
  result: HealthCheckResult,
  delayMs: number = 0,
): HealthCheck {
  return {
    id,
    name: id,
    async execute(context: HealthCheckContext): Promise<HealthCheckResult> {
      if (delayMs > 0 && !context.signal.aborted) {
        while (context.clock.now().getTime() - context.startedAt.getTime() < delayMs) {
          await Promise.resolve();
          if (context.signal.aborted) break;
        }
      }
      if (context.signal.aborted) {
        return unhealthy(id, 'aborted');
      }
      return result;
    },
  };
}

export function hangingCheck(id: string): HealthCheck {
  return {
    id,
    name: id,
    async execute(context: HealthCheckContext): Promise<HealthCheckResult> {
      while (!context.signal.aborted) {
        await Promise.resolve();
      }
      return unhealthy(id, 'timed out');
    },
  };
}

export function createConfig(): Readonly<Record<string, unknown>> {
  return {};
}

export function createDefaultEvaluatorOptions(overrides?: Record<string, unknown>) {
  const clock = new FakeClock(new Date(0));
  const timeoutProvider = new FakeTimeoutProvider();
  const idGenerator = new SeqIdGenerator();

  return {
    registry: undefined as never,
    clock,
    logger: new NoopLogger(),
    configuration: createConfig(),
    idGenerator,
    timeoutProvider,
    options: undefined,
    ...overrides,
  };
}
