import { RuntimeState } from './runtime-state.js';

export class DuplicateServiceError extends Error {
  constructor(serviceId: string) {
    super(`Service with id '${serviceId}' is already registered`);
    this.name = 'DuplicateServiceError';
  }
}

export class InvalidRuntimeStateError extends Error {
  readonly expected: RuntimeState;
  readonly actual: RuntimeState;

  constructor(expected: RuntimeState, actual: RuntimeState) {
    super(`Invalid state transition: expected ${expected}, current state is ${actual}`);
    this.name = 'InvalidRuntimeStateError';
    this.expected = expected;
    this.actual = actual;
  }
}

export class RuntimeStartupError extends Error {
  readonly serviceId: string;

  constructor(serviceId: string, cause: Error) {
    super(`Service '${serviceId}' failed to initialize: ${cause.message}`, { cause });
    this.name = 'RuntimeStartupError';
    this.serviceId = serviceId;
  }
}

export class RuntimeShutdownError extends Error {
  readonly errors: readonly Error[];

  constructor(errors: Error[]) {
    super(`Runtime shutdown completed with ${errors.length} error(s)`);
    this.name = 'RuntimeShutdownError';
    this.errors = Object.freeze([...errors]);
  }
}
