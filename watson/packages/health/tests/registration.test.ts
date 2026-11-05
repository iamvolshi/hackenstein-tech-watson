import {
  HealthRegistry,
  HealthCheck,
  HealthCheckType,
  DuplicateHealthCheckError,
  InvalidHealthCheckError,
  HealthRegistryDisposedError,
  healthy,
} from '../src/index.js';

describe('registration', () => {
  it('registers one check', () => {
    const registry = new HealthRegistry();
    const check: HealthCheck = {
      id: 'db',
      name: 'Database',
      async execute() { return healthy('db'); },
    };
    registry.register(check);
    expect(registry.count).toBe(1);
  });

  it('registers many checks', () => {
    const registry = new HealthRegistry();
    for (let i = 0; i < 5; i++) {
      registry.register({
        id: `check-${i}`,
        name: `Check ${i}`,
        async execute() { return healthy(`check-${i}`); },
      });
    }
    expect(registry.count).toBe(5);
  });

  it('rejects duplicate IDs', () => {
    const registry = new HealthRegistry();
    const check: HealthCheck = {
      id: 'dup',
      name: 'Dup',
      async execute() { return healthy('dup'); },
    };
    registry.register(check);
    expect(() => registry.register(check)).toThrow(DuplicateHealthCheckError);
  });

  it('rejects empty ID', () => {
    const registry = new HealthRegistry();
    const check: HealthCheck = {
      id: '',
      name: 'Empty',
      async execute() { return healthy(''); },
    };
    expect(() => registry.register(check)).toThrow(InvalidHealthCheckError);
  });

  it('uses default options when not provided', () => {
    const registry = new HealthRegistry();
    const check: HealthCheck = {
      id: 'defaults',
      name: 'Defaults',
      async execute() { return healthy('defaults'); },
    };
    const reg = registry.register(check);
    expect(reg.priority).toBe(0);
    expect(reg.critical).toBe(false);
    expect(reg.tags).toEqual([]);
    expect(reg.types).toEqual([HealthCheckType.Diagnostic]);
  });

  it('unregisters a check', () => {
    const registry = new HealthRegistry();
    const check: HealthCheck = {
      id: 'temp',
      name: 'Temp',
      async execute() { return healthy('temp'); },
    };
    registry.register(check);
    expect(registry.unregister('temp')).toBe(true);
    expect(registry.count).toBe(0);
  });

  it('returns false when unregistering unknown check', () => {
    const registry = new HealthRegistry();
    expect(registry.unregister('nonexistent')).toBe(false);
  });

  it('dispose clears all registrations', () => {
    const registry = new HealthRegistry();
    registry.register({
      id: 'a', name: 'A',
      async execute() { return healthy('a'); },
    });
    registry.register({
      id: 'b', name: 'B',
      async execute() { return healthy('b'); },
    });
    registry.dispose();
    expect(registry.count).toBe(0);
    expect(registry.disposed).toBe(true);
  });

  it('rejects registration after dispose', () => {
    const registry = new HealthRegistry();
    registry.dispose();
    expect(() =>
      registry.register({
        id: 'late', name: 'Late',
        async execute() { return healthy('late'); },
      }),
    ).toThrow(HealthRegistryDisposedError);
  });
});
