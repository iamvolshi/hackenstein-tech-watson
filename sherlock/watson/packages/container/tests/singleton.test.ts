import {
  ContainerBuilder,
  createToken,
  ServiceProvider,
} from '../src/index.js';

const ENGINE = createToken<string>('engine');
const COUNTER = createToken<{ count: number }>('counter');

describe('singleton', () => {
  it('returns the same instance on every resolve', () => {
    const builder = new ContainerBuilder();
    builder.registerSingleton(COUNTER, () => ({ count: 0 }));
    const container = builder.build();

    const a = container.resolve(COUNTER);
    const b = container.resolve(COUNTER);
    expect(a).toBe(b);
  });

  it('shares singleton across scopes', () => {
    const builder = new ContainerBuilder();
    builder.registerSingleton(ENGINE, () => 'v8');
    const container = builder.build();
    const child = container.createScope();

    expect(container.resolve(ENGINE)).toBe('v8');
    expect(child.resolve(ENGINE)).toBe('v8');
    expect(container.resolve(ENGINE)).toBe(child.resolve(ENGINE));
  });

  it('caches factory result permanently', () => {
    let callCount = 0;
    const builder = new ContainerBuilder();
    builder.registerSingleton(COUNTER, () => {
      callCount++;
      return { count: callCount };
    });
    const container = builder.build();

    container.resolve(COUNTER);
    container.resolve(COUNTER);
    container.resolve(COUNTER);

    expect(callCount).toBe(1);
  });

  it('singleton factory receives provider', () => {
    const DEP_A = createToken<number>('dep.a');
    const DEP_B = createToken<string>('dep.b');

    const builder = new ContainerBuilder();
    builder.registerSingleton(DEP_A, () => 42);
    builder.registerSingleton(DEP_B, (p: ServiceProvider) => {
      const val = p.resolve(DEP_A);
      return `value-${val}`;
    });
    const container = builder.build();

    expect(container.resolve(DEP_B)).toBe('value-42');
  });

  it('singletons are resolved once across nested scopes', () => {
    let count = 0;
    const VALUE = createToken<number>('value');

    const builder = new ContainerBuilder();
    builder.registerSingleton(VALUE, () => ++count);
    const container = builder.build();

    expect(container.resolve(VALUE)).toBe(1);
    const child = container.createScope();
    expect(child.resolve(VALUE)).toBe(1);
    const grandchild = child.createScope();
    expect(grandchild.resolve(VALUE)).toBe(1);
    expect(count).toBe(1);
  });
});
