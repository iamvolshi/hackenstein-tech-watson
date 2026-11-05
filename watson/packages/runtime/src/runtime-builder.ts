import { randomUUID } from 'node:crypto';
import type { RuntimeService } from './runtime-service.js';
import { NoopLogger } from '@archetron/watson-logging';
import type { Logger } from '@archetron/watson-logging';
import { DuplicateServiceError } from './errors.js';
import { Runtime } from './runtime.js';
import type { RuntimeContext } from './runtime-context.js';
import { RuntimeState } from './runtime-state.js';

export class RuntimeBuilder {
  private _services: RuntimeService[] = [];
  private _environment = 'development';
  private _configuration: Record<string, unknown> = {};
  private _logger: Logger = new NoopLogger();
  private _runtimeVersion = '0.0.0';
  private _built = false;

  withService(service: RuntimeService): this {
    this.ensureNotBuilt();
    if (this._services.some(s => s.id === service.id)) {
      throw new DuplicateServiceError(service.id);
    }
    this._services.push(service);
    return this;
  }

  withEnvironment(environment: string): this {
    this.ensureNotBuilt();
    this._environment = environment;
    return this;
  }

  withConfiguration(config: Record<string, unknown>): this {
    this.ensureNotBuilt();
    this._configuration = { ...config };
    return this;
  }

  withLogger(logger: Logger): this {
    this.ensureNotBuilt();
    this._logger = logger;
    return this;
  }

  withRuntimeVersion(version: string): this {
    this.ensureNotBuilt();
    this._runtimeVersion = version;
    return this;
  }

  build(): Runtime {
    this.ensureNotBuilt();
    this._built = true;

    const context: RuntimeContext = {
      runtimeId: randomUUID(),
      runtimeVersion: this._runtimeVersion,
      startupTimestamp: 0,
      environment: this._environment,
      configuration: Object.freeze({ ...this._configuration }),
    };

    const runtimeState = RuntimeState.CONFIGURED;

    return new Runtime(context, this._services, this._logger, runtimeState);
  }

  private ensureNotBuilt(): void {
    if (this._built) {
      throw new Error('RuntimeBuilder has already been used to build a Runtime');
    }
  }
}
