import {
  ContainerBuilder,
  createToken,
  DuplicateServiceRegistrationError,
  InvalidServiceDescriptorError,
} from '../src/index.js';

const LOGGER = createToken<string>('logger');
const CONFIG = createToken<{ port: number }>('config');

describe('registration', () => {
  it('registers a singleton', () => {
    const builder = new ContainerBuilder();
    builder.registerSingleton(LOGGER, () => 'console');
    const container = builder.build();
    expect(container.resolve(LOGGER)).toBe('console');
  });

  it('registers a scoped service', () => {
    const builder = new ContainerBuilder();
    builder.registerScoped(LOGGER, () => 'scoped-logger');
    const container = builder.build();
    expect(container.resolve(LOGGER)).toBe('scoped-logger');
  });

  it('registers a transient service', () => {
    const builder = new ContainerBuilder();
    builder.registerTransient(CONFIG, () => ({ port: 8080 }));
    const container = builder.build();
    expect(container.resolve(CONFIG)).toEqual({ port: 8080 });
  });

  it('rejects duplicate registration', () => {
    const builder = new ContainerBuilder();
    builder.registerSingleton(LOGGER, () => 'first');
    expect(() =>
      builder.registerSingleton(LOGGER, () => 'second'),
    ).toThrow(DuplicateServiceRegistrationError);
  });

  it('rejects duplicate registration across methods', () => {
    const builder = new ContainerBuilder();
    builder.registerSingleton(LOGGER, () => 'first');
    expect(() =>
      builder.registerTransient(LOGGER, () => 'second'),
    ).toThrow(DuplicateServiceRegistrationError);
  });

  it('rejects null factory', () => {
    const builder = new ContainerBuilder();
    expect(() =>
      builder.registerSingleton(
        createToken<unknown>('bad'),
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        null as any,
      ),
    ).toThrow(InvalidServiceDescriptorError);
  });

  it('builder is chainable', () => {
    const A = createToken<string>('a');
    const B = createToken<string>('b');

    const builder = new ContainerBuilder();
    builder
      .registerSingleton(A, () => 'a')
      .registerSingleton(B, () => 'b');

    const container = builder.build();
    expect(container.resolve(A)).toBe('a');
    expect(container.resolve(B)).toBe('b');
  });
});
