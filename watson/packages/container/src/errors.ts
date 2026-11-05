export abstract class ContainerError extends Error {
  constructor(message: string) {
    super(message);
    this.name = this.constructor.name;
  }
}

export class DuplicateServiceRegistrationError extends ContainerError {
  constructor(tokenId: string) {
    super(`Service '${tokenId}' is already registered`);
    this.tokenId = tokenId;
  }

  readonly tokenId: string;
}

export class ServiceNotRegisteredError extends ContainerError {
  constructor(tokenId: string) {
    super(`Service '${tokenId}' is not registered`);
    this.tokenId = tokenId;
  }

  readonly tokenId: string;
}

export class CircularDependencyError extends ContainerError {
  constructor(path: string) {
    super(`Circular dependency detected: ${path}`);
    this.path = path;
  }

  readonly path: string;
}

export class ContainerDisposedError extends ContainerError {
  constructor() {
    super('Container has been disposed');
  }
}

export class InvalidServiceDescriptorError extends ContainerError {
  constructor(tokenId: string, reason: string) {
    super(`Invalid service descriptor for '${tokenId}': ${reason}`);
    this.tokenId = tokenId;
    this.reason = reason;
  }

  readonly tokenId: string;
  readonly reason: string;
}

export class AggregateDisposalError extends ContainerError {
  constructor(readonly errors: readonly Error[]) {
    const messages = errors.map((e) => `  - ${e.message}`).join('\n');
    super(`Disposal failed with ${errors.length} error(s):\n${messages}`);
  }
}
