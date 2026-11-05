import type { ModuleId } from './module-id.js';

export class ModuleError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ModuleError';
  }
}

export class DuplicateModuleError extends ModuleError {
  override name: string = 'DuplicateModuleError';
  readonly moduleId: ModuleId;

  constructor(moduleId: ModuleId) {
    super(`Duplicate module: ${moduleId}`);
    this.moduleId = moduleId;
  }
}

export class MissingModuleDependencyError extends ModuleError {
  override name: string = 'MissingModuleDependencyError';
  readonly moduleId: ModuleId;
  readonly missingDependency: ModuleId;

  constructor(moduleId: ModuleId, missingDependency: ModuleId) {
    super(`Module ${moduleId} has missing dependency: ${missingDependency}`);
    this.moduleId = moduleId;
    this.missingDependency = missingDependency;
  }
}

export class ModuleDependencyCycleError extends ModuleError {
  override name: string = 'ModuleDependencyCycleError';

  constructor() {
    super('Module dependency cycle detected');
  }
}

export class ModuleInitializationError extends ModuleError {
  override name: string = 'ModuleInitializationError';
  readonly moduleId: ModuleId;
  override readonly cause: Error;

  constructor(moduleId: ModuleId, cause: Error) {
    super(`Module ${moduleId} initialization failed: ${cause.message}`);
    this.moduleId = moduleId;
    this.cause = cause;
  }
}

export class ModuleShutdownError extends ModuleError {
  override name: string = 'ModuleShutdownError';
  readonly moduleId: ModuleId;
  override readonly cause: Error;

  constructor(moduleId: ModuleId, cause: Error) {
    super(`Module ${moduleId} shutdown failed: ${cause.message}`);
    this.moduleId = moduleId;
    this.cause = cause;
  }
}

export class AggregateModuleShutdownError extends ModuleError {
  override name: string = 'AggregateModuleShutdownError';
  readonly errors: readonly ModuleShutdownError[];

  constructor(errors: ModuleShutdownError[]) {
    const messages = errors.map((e) => `[${e.moduleId}] ${e.message}`);
    super(`Module shutdown failures: ${messages.join('; ')}`);
    this.errors = errors;
  }
}
