export abstract class ConfigurationError extends Error {
  constructor(message: string, cause?: unknown) {
    super(message, cause !== undefined ? { cause } : undefined);
    this.name = this.constructor.name;
  }
}

export class ConfigurationValidationError extends ConfigurationError {
  constructor(key: string, reason: string) {
    super(`Validation failed for '${key}': ${reason}`);
    this.key = key;
    this.reason = reason;
  }

  readonly key: string;
  readonly reason: string;
}

export class ConfigurationProviderError extends ConfigurationError {
  constructor(id: string, message: string, cause?: unknown) {
    super(`Provider '${id}' failed: ${message}`, cause);
    this.providerId = id;
  }

  readonly providerId: string;
}

export class DuplicateLayerError extends ConfigurationError {
  constructor(id: string) {
    super(`Duplicate layer '${id}'`);
    this.layerId = id;
  }

  readonly layerId: string;
}

export class InvalidConfigurationError extends ConfigurationError {}

export class MergeConflictError extends ConfigurationError {
  constructor(key: string, message: string) {
    super(`Merge conflict at '${key}': ${message}`);
    this.key = key;
  }

  readonly key: string;
}
