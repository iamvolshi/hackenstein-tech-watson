import {
  ContainerBuilder,
  createToken,
  ServiceProvider,
  CircularDependencyError,
} from '../src/index.js';

describe('circular dependency', () => {
  it('detects direct cycle', () => {
    const A = createToken<string>('a');

    const builder = new ContainerBuilder();
    builder.registerSingleton(A, (p: ServiceProvider) => p.resolve(A));

    const container = builder.build();
    expect(() => container.resolve(A)).toThrow(CircularDependencyError);
  });

  it('detects indirect cycle', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');

    const builder = new ContainerBuilder();
    builder.registerSingleton(A, (p: ServiceProvider) => p.resolve(B));
    builder.registerSingleton(B, (p: ServiceProvider) => p.resolve(A));

    const container = builder.build();
    expect(() => container.resolve(A)).toThrow(CircularDependencyError);
  });

  it('detects three-node cycle', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');
    const C = createToken<string>('c');

    const builder = new ContainerBuilder();
    builder.registerSingleton(A, (p: ServiceProvider) => p.resolve(B));
    builder.registerSingleton(B, (p: ServiceProvider) => p.resolve(C));
    builder.registerSingleton(C, (p: ServiceProvider) => p.resolve(A));

    const container = builder.build();
    expect(() => container.resolve(A)).toThrow(CircularDependencyError);
  });

  it('includes dependency path in error', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');

    const builder = new ContainerBuilder();
    builder.registerSingleton(A, (p: ServiceProvider) => p.resolve(B));
    builder.registerSingleton(B, (p: ServiceProvider) => p.resolve(A));

    const container = builder.build();
    try {
      container.resolve(A);
      fail('Should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(CircularDependencyError);
      expect((err as CircularDependencyError).path).toContain('a');
      expect((err as CircularDependencyError).path).toContain('b');
    }
  });

  it('does not throw false positive for diamond dependency', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');
    const C = createToken<string>('c');

    const builder = new ContainerBuilder();
    builder.registerSingleton(A, () => 'a');
    builder.registerSingleton(B, (p: ServiceProvider) => `${p.resolve(A)}-b`);
    builder.registerSingleton(C, (p: ServiceProvider) => `${p.resolve(A)}-${p.resolve(B)}`);

    const container = builder.build();
    expect(container.resolve(C)).toBe('a-a-b');
  });

  it('detects cycle in scoped services', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');

    const builder = new ContainerBuilder();
    builder.registerScoped(A, (p: ServiceProvider) => p.resolve(B));
    builder.registerScoped(B, (p: ServiceProvider) => p.resolve(A));

    const container = builder.build();
    expect(() => container.resolve(A)).toThrow(CircularDependencyError);
  });

  it('detects cycle in transient services', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');

    const builder = new ContainerBuilder();
    builder.registerTransient(A, (p: ServiceProvider) => p.resolve(B));
    builder.registerTransient(B, (p: ServiceProvider) => p.resolve(A));

    const container = builder.build();
    expect(() => container.resolve(A)).toThrow(CircularDependencyError);
  });
});
