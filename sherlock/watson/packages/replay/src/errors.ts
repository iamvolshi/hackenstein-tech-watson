export abstract class ReplayError extends Error {
  constructor(message: string, cause?: unknown) {
    super(message, cause !== undefined ? { cause } : undefined);
    this.name = this.constructor.name;
  }
}

export class ReplaySourceError extends ReplayError {
  constructor(message: string, cause?: unknown) {
    super(message, cause);
  }
}

export class ReplayAbortedError extends ReplayError {
  constructor() {
    super('Replay was aborted');
  }
}

export class ReplayReducerError extends ReplayError {
  constructor(message: string, cause?: unknown) {
    super(message, cause);
  }
}
