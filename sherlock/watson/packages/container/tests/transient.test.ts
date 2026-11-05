import {
  ContainerBuilder,
  createToken,
  ServiceProvider,
} from '../src/index.js';

const INSTANCE = createToken<{ id: number }>('instance');
const DEP_A = createToken<number>('dep.a');

describe('transient', () => {
  it('returns a new instance on each resolve', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerTransient(INSTANCE, () => ({ id: ++counter }));
    const container = builder.build();

    const a = container.resolve(INSTANCE);
    const b = container.resolve(INSTANCE);
    expect(a).not.toBe(b);
    expect(a.id).toBe(1);
    expect(b.id).toBe(2);
  });

  it('transient instances are never cached', () => {
    const builder = new ContainerBuilder();
    builder.registerTransient(DEP_A, () => Math.random());
    const container = builder.build();

    const a = container.resolve(DEP_A);
    const b = container.resolve(DEP_A);
    expect(a).not.toBe(b);
  });

  it('transient factory receives provider', () => {
    const DEP_B = createToken<string>('dep.b');

    const builder = new ContainerBuilder();
    builder.registerSingleton(DEP_A, () => 99);
    builder.registerTransient(DEP_B, (p: ServiceProvider) => {
      const val = p.resolve(DEP_A);
      return `transient-${val}`;
    });
    const container = builder.build();

    expect(container.resolve(DEP_B)).toBe('transient-99');
  });

  it('transient does not share instances across scopes', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerTransient(INSTANCE, () => ({ id: ++counter }));
    const container = builder.build();
    const child = container.createScope();

    const a = container.resolve(INSTANCE);
    const b = child.resolve(INSTANCE);
    const c = child.resolve(INSTANCE);

    expect(a.id).toBe(1);
    expect(b.id).toBe(2);
    expect(c.id).toBe(3);
  });
});
