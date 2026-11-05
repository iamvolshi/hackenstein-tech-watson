export abstract class ProjectionError extends Error {
  constructor(message: string) {
    super(message);
    this.name = this.constructor.name;
  }
}

export class InvalidProjectionDefinitionError extends ProjectionError {}

export class ProjectionSourceError extends ProjectionError {
  constructor(message: string, cause?: unknown) {
    super(message);
    this.cause = cause;
  }
}

export class ProjectionRepositoryError extends ProjectionError {
  constructor(message: string, cause?: unknown) {
    super(message);
    this.cause = cause;
  }
}

export class ProjectionApplicationError extends ProjectionError {
  constructor(message: string, sequence: number, cause?: unknown) {
    super(message);
    this.cause = cause;
    this.sequence = sequence;
  }

  readonly sequence: number;
}

export class ProjectionVersionMismatchError extends ProjectionError {
  constructor(
    projectionId: string,
    expected: number,
    actual: number,
  ) {
    super(
      `Projection '${projectionId}' version mismatch: expected ${expected}, got ${actual}`,
    );
    this.projectionId = projectionId;
    this.expected = expected;
    this.actual = actual;
  }

  readonly projectionId: string;
  readonly expected: number;
  readonly actual: number;
}

export class ProjectionSequenceError extends ProjectionError {
  constructor(projectionId: string, current: number, attempted: number) {
    super(
      `Projection '${projectionId}' sequence error: current ${current}, attempted ${attempted}`,
    );
    this.projectionId = projectionId;
    this.current = current;
    this.attempted = attempted;
  }

  readonly projectionId: string;
  readonly current: number;
  readonly attempted: number;
}
