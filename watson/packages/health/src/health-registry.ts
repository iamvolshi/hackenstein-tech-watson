import type { HealthCheck } from './health-check.js';
import { HealthCheckType } from './health-check-type.js';
import type { HealthCheckRegistration } from './health-check-registration.js';
import {
  DuplicateHealthCheckError,
  InvalidHealthCheckError,
  HealthRegistryDisposedError,
} from './health-errors.js';
import { deepFreeze } from './deep-freeze.js';

export interface HealthRegistryOptions {
  readonly types?: readonly HealthCheckType[];
  readonly priority?: number;
  readonly timeoutMs?: number;
  readonly critical?: boolean;
  readonly tags?: readonly string[];
}

export class HealthRegistry {
  private readonly _registrations: Map<string, HealthCheckRegistration>;
  private _nextOrder: number;
  private _disposed: boolean;

  constructor() {
    this._registrations = new Map();
    this._nextOrder = 0;
    this._disposed = false;
  }

  register(check: HealthCheck, options?: HealthRegistryOptions): HealthCheckRegistration {
    this.ensureNotDisposed();

    if (!check.id || check.id.length === 0) {
      throw new InvalidHealthCheckError('check id must be non-empty');
    }
    if (!check.name || check.name.length === 0) {
      throw new InvalidHealthCheckError('check name must be non-empty');
    }
    if (this._registrations.has(check.id)) {
      throw new DuplicateHealthCheckError(check.id);
    }

    const types = options?.types ?? [HealthCheckType.Diagnostic];

    const registration: HealthCheckRegistration = {
      check,
      types: deepFreeze([...types]) as readonly HealthCheckType[],
      priority: options?.priority ?? 0,
      registrationOrder: this._nextOrder++,
      ...(options?.timeoutMs !== undefined ? { timeoutMs: options.timeoutMs } : {}),
      critical: options?.critical ?? false,
      tags: deepFreeze([...(options?.tags ?? [])]) as readonly string[],
    };

    this._registrations.set(check.id, registration);
    return registration;
  }

  unregister(checkId: string): boolean {
    this.ensureNotDisposed();
    return this._registrations.delete(checkId);
  }

  getByType(type: HealthCheckType): readonly HealthCheckRegistration[] {
    this.ensureNotDisposed();
    const result: HealthCheckRegistration[] = [];
    for (const reg of this._registrations.values()) {
      if (reg.types.includes(type)) {
        result.push(reg);
      }
    }
    return deepFreeze(result);
  }

  getAll(): readonly HealthCheckRegistration[] {
    this.ensureNotDisposed();
    return deepFreeze([...this._registrations.values()]);
  }

  dispose(): void {
    this._disposed = true;
    this._registrations.clear();
  }

  get disposed(): boolean {
    return this._disposed;
  }

  get count(): number {
    return this._registrations.size;
  }

  private ensureNotDisposed(): void {
    if (this._disposed) {
      throw new HealthRegistryDisposedError();
    }
  }
}
