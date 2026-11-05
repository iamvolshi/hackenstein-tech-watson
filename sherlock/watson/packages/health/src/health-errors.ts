export class HealthError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'HealthError';
  }
}

export class DuplicateHealthCheckError extends HealthError {
  override name: string = 'DuplicateHealthCheckError';
  readonly checkId: string;

  constructor(checkId: string) {
    super(`Duplicate health check: ${checkId}`);
    this.checkId = checkId;
  }
}

export class InvalidHealthCheckError extends HealthError {
  override name: string = 'InvalidHealthCheckError';
}

export class InvalidHealthOptionsError extends HealthError {
  override name: string = 'InvalidHealthOptionsError';
}

export class HealthRegistryDisposedError extends HealthError {
  override name: string = 'HealthRegistryDisposedError';

  constructor() {
    super('HealthRegistry has been disposed');
  }
}

export class HealthEvaluatorDisposedError extends HealthError {
  override name: string = 'HealthEvaluatorDisposedError';

  constructor() {
    super('HealthEvaluator has been disposed');
  }
}

export class HealthClockError extends HealthError {
  override name: string = 'HealthClockError';
}

export class HealthEvaluationError extends HealthError {
  override name: string = 'HealthEvaluationError';
  readonly evaluationId: string;

  constructor(evaluationId: string, message: string) {
    super(message);
    this.evaluationId = evaluationId;
  }
}
