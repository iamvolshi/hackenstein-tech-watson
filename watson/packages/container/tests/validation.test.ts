import {
  ContainerBuilder,
  createToken,
  ServiceNotRegisteredError,
  ContainerDisposedError,
} from '../src/index.js';

const A = createToken<string>('a');

describe('validation', () => {
  it('throws when resolving unknown token', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    expect(() => container.resolve(A)).toThrow(ServiceNotRegisteredError);
  });

  it('throws when resolving unknown token on child scope', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    const child = container.createScope();
    expect(() => child.resolve(A)).toThrow(ServiceNotRegisteredError);
  });

  it('errors include token id', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    try {
      container.resolve(A);
      fail('Should have thrown');
    } catch (err) {
      expect((err as ServiceNotRegisteredError).tokenId).toBe('a');
    }
  });

  it('duplicate error includes token id', () => {
    const builder = new ContainerBuilder();
    builder.registerSingleton(A, () => 'first');
    try {
      builder.registerSingleton(A, () => 'second');
      fail('Should have thrown');
    } catch (err) {
      expect((err as { tokenId: string }).tokenId).toBe('a');
    }
  });

  it('disposed container throws consistent error', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    container.dispose();
    expect(() => container.resolve(A)).toThrow(ContainerDisposedError);
  });

  it('child scope from disposed container throws', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    container.dispose();
    expect(() => container.createScope()).toThrow(ContainerDisposedError);
  });

  it('disposal is idempotent', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    container.dispose();
    expect(() => container.dispose()).not.toThrow();
  });

  it('build produces container with no eager instantiation', () => {
    let called = false;
    const builder = new ContainerBuilder();
    builder.registerSingleton(A, () => {
      called = true;
      return 'test';
    });
    builder.build();
    expect(called).toBe(false);
  });
});
