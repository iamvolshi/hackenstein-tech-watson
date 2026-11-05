import {
  ModuleError,
  DuplicateModuleError,
  MissingModuleDependencyError,
  ModuleDependencyCycleError,
  ModuleInitializationError,
  ModuleShutdownError,
  AggregateModuleShutdownError,
} from '../src/index.js';

describe('errors', () => {
  it('ModuleError is base error type', () => {
    const err = new ModuleError('test');
    expect(err).toBeInstanceOf(Error);
    expect(err.name).toBe('ModuleError');
  });

  it('DuplicateModuleError includes module id', () => {
    const err = new DuplicateModuleError('logging' as never);
    expect(err.moduleId).toBe('logging');
    expect(err.message).toContain('logging');
  });

  it('MissingModuleDependencyError includes module and dependency', () => {
    const err = new MissingModuleDependencyError(
      'config' as never,
      'database' as never,
    );
    expect(err.moduleId).toBe('config');
    expect(err.missingDependency).toBe('database');
  });

  it('ModuleDependencyCycleError is thrown', () => {
    const err = new ModuleDependencyCycleError();
    expect(err.message).toContain('cycle');
  });

  it('ModuleInitializationError preserves cause', () => {
    const cause = new Error('db connection failed');
    const err = new ModuleInitializationError('database' as never, cause);
    expect(err.moduleId).toBe('database');
    expect(err.cause).toBe(cause);
    expect(err.message).toContain('db connection failed');
  });

  it('ModuleShutdownError preserves cause', () => {
    const cause = new Error('timeout');
    const err = new ModuleShutdownError('cache' as never, cause);
    expect(err.moduleId).toBe('cache');
    expect(err.cause).toBe(cause);
  });

  it('AggregateModuleShutdownError collects multiple errors', () => {
    const errors = [
      new ModuleShutdownError('a' as never, new Error('e1')),
      new ModuleShutdownError('b' as never, new Error('e2')),
    ];
    const err = new AggregateModuleShutdownError(errors);
    expect(err.errors).toHaveLength(2);
    expect(err.message).toContain('e1');
    expect(err.message).toContain('e2');
  });
});
