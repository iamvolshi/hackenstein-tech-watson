import {
  ContainerBuilder,
  createToken,
  ServiceProvider,
} from '../src/index.js';

const SCOPED = createToken<{ id: number }>('scoped');
const DEP_A = createToken<number>('dep.a');

describe('scoped', () => {
  it('same instance within scope', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerScoped(SCOPED, () => ({ id: ++counter }));
    const container = builder.build();

    const a = container.resolve(SCOPED);
    const b = container.resolve(SCOPED);
    expect(a).toBe(b);
    expect(counter).toBe(1);
  });

  it('different instances across scopes', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerScoped(SCOPED, () => ({ id: ++counter }));
    const container = builder.build();
    const child = container.createScope();

    const rootA = container.resolve(SCOPED);
    const childA = child.resolve(SCOPED);
    expect(rootA).not.toBe(childA);
    expect(rootA.id).toBe(1);
    expect(childA.id).toBe(2);
  });

  it('scoped service can depend on scoped dependencies', () => {
    const DEP_B = createToken<string>('dep.b');

    const builder = new ContainerBuilder();
    builder.registerScoped(DEP_A, () => 42);
    builder.registerScoped(DEP_B, (p: ServiceProvider) => {
      return `result-${p.resolve(DEP_A)}`;
    });
    const container = builder.build();

    expect(container.resolve(DEP_B)).toBe('result-42');
  });

  it('nested scopes are independent', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerScoped(SCOPED, () => ({ id: ++counter }));
    const container = builder.build();
    const child1 = container.createScope();
    const child2 = container.createScope();

    const c1 = child1.resolve(SCOPED);
    const c2 = child2.resolve(SCOPED);
    expect(c1).not.toBe(c2);
    expect(c1.id).toBe(1);
    expect(c2.id).toBe(2);
  });

  it('grandchild scope is independent of child', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerScoped(SCOPED, () => ({ id: ++counter }));
    const container = builder.build();
    const child = container.createScope();
    const grandchild = child.createScope();

    const rootVal = container.resolve(SCOPED);
    const childVal = child.resolve(SCOPED);
    const grandchildVal = grandchild.resolve(SCOPED);

    expect(rootVal.id).toBe(1);
    expect(childVal.id).toBe(2);
    expect(grandchildVal.id).toBe(3);
  });

  it('scoped caches per scope', () => {
    const builder = new ContainerBuilder();
    let counter = 0;
    builder.registerScoped(SCOPED, () => ({ id: ++counter }));
    const container = builder.build();

    container.resolve(SCOPED);
    const child = container.createScope();
    child.resolve(SCOPED);
    child.resolve(SCOPED);

    expect(counter).toBe(2);
  });
});
