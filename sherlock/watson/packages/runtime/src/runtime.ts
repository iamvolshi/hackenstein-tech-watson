import type { RuntimeService } from './runtime-service.js';
import type { RuntimeContext } from './runtime-context.js';
import type { Logger } from '@archetron/watson-logging';
import { RuntimeState } from './runtime-state.js';
import { InvalidRuntimeStateError, RuntimeStartupError, RuntimeShutdownError } from './errors.js';

export class Runtime {
  private _state: RuntimeState;
  private readonly _context: RuntimeContext;
  private readonly _services: readonly RuntimeService[];
  private readonly _logger: Logger;

  constructor(
    context: RuntimeContext,
    services: RuntimeService[],
    logger: Logger,
    initialState: RuntimeState = RuntimeState.CONFIGURED,
  ) {
    this._context = context;
    this._services = [...services];
    this._logger = logger;
    this._state = initialState;
  }

  get state(): RuntimeState {
    return this._state;
  }

  get context(): RuntimeContext {
    return this._context;
  }

  async start(): Promise<RuntimeContext> {
    this.assertState(RuntimeState.CONFIGURED);
    this._state = RuntimeState.STARTING;

    const startupTimestamp = Date.now();
    const startContext: RuntimeContext = {
      ...this._context,
      startupTimestamp,
    };

    const initialized: RuntimeService[] = [];
    let currentServiceId: string | undefined;

    try {
      for (const service of this._services) {
        currentServiceId = service.id;
        this._logger.info(`Initializing service: ${service.id}`);
        await service.initialize(startContext);
        initialized.push(service);
      }

      this._state = RuntimeState.RUNNING;
      return startContext;
    } catch (err: unknown) {
      this._logger.error('Service initialization failed, rolling back');
      await this.rollback(initialized);
      throw new RuntimeStartupError(
        currentServiceId ?? 'unknown',
        err instanceof Error ? err : new Error(String(err)),
      );
    }
  }

  async shutdown(): Promise<void> {
    this.assertState(RuntimeState.RUNNING);
    this._state = RuntimeState.STOPPING;

    const errors: Error[] = [];

    const reversed = [...this._services].reverse();
    for (const service of reversed) {
      try {
        this._logger.info(`Shutting down service: ${service.id}`);
        await service.shutdown();
      } catch (err: unknown) {
        const error = err instanceof Error ? err : new Error(String(err));
        errors.push(error);
        this._logger.error(`Service shutdown failed: ${service.id} — ${error.message}`);
      }
    }

    this._state = RuntimeState.STOPPED;

    if (errors.length > 0) {
      throw new RuntimeShutdownError(errors);
    }
  }

  private async rollback(services: RuntimeService[]): Promise<void> {
    const reversed = [...services].reverse();
    for (const service of reversed) {
      try {
        await service.shutdown();
      } catch {
        this._logger.error(`Rollback shutdown failed for service: ${service.id}`);
      }
    }
    this._state = RuntimeState.STOPPED;
  }

  private assertState(expected: RuntimeState): void {
    if (this._state !== expected) {
      throw new InvalidRuntimeStateError(expected, this._state);
    }
  }
}
