import {
  ContainerBuilder,
  createToken,
  Disposable,
  AggregateDisposalError,
  ContainerDisposedError,
} from '../src/index.js';

describe('disposal', () => {
  it('disposes scoped services in reverse creation order', () => {
    const A = createToken<Disposable>('a');
    const B = createToken<Disposable>('b');

    const builder = new ContainerBuilder();
    const order: number[] = [];

    builder.registerScoped(A, () => ({
      dispose: () => order.push(1),
    }));
    builder.registerScoped(B, () => ({
      dispose: () => order.push(2),
    }));

    const container = builder.build();
    container.resolve(A);
    container.resolve(B);
    container.dispose();

    expect(order).toEqual([2, 1]);
  });

  it('disposes singletons in reverse creation order when root disposed', () => {
    const A = createToken<Disposable>('a');
    const B = createToken<Disposable>('b');

    const builder = new ContainerBuilder();
    const order: number[] = [];

    builder.registerSingleton(A, () => ({
      dispose: () => order.push(1),
    }));
    builder.registerSingleton(B, () => ({
      dispose: () => order.push(2),
    }));

    const container = builder.build();
    container.resolve(A);
    container.resolve(B);
    container.dispose();

    expect(order).toEqual([2, 1]);
  });

  it('disposes scoped before singletons', () => {
    const SCOPED = createToken<Disposable>('scoped');
    const SINGLETON = createToken<Disposable>('singleton');

    const builder = new ContainerBuilder();
    const order: number[] = [];

    builder.registerSingleton(SINGLETON, () => ({
      dispose: () => order.push('singleton'),
    }));
    builder.registerScoped(SCOPED, () => ({
      dispose: () => order.push('scoped'),
    }));

    const container = builder.build();
    container.resolve(SINGLETON);
    container.resolve(SCOPED);
    container.dispose();

    expect(order).toEqual(['scoped', 'singleton']);
  });

  it('disposing child scope does not dispose singletons', () => {
    const SINGLETON = createToken<Disposable>('singleton');
    let disposed = false;

    const builder = new ContainerBuilder();
    builder.registerSingleton(SINGLETON, () => ({
      dispose: () => { disposed = true; },
    }));

    const container = builder.build();
    const child = container.createScope();
    child.dispose();

    expect(disposed).toBe(false);
  });

  it('disposing child scope disposes child scoped services', () => {
    const SCOPED = createToken<Disposable>('scoped');
    let disposed = false;

    const builder = new ContainerBuilder();
    builder.registerScoped(SCOPED, () => ({
      dispose: () => { disposed = true; },
    }));

    const container = builder.build();
    const child = container.createScope();
    child.resolve(SCOPED);
    child.dispose();

    expect(disposed).toBe(true);
  });

  it('container rejects resolve after disposal', () => {
    const A = createToken<string>('a');

    const builder = new ContainerBuilder();
    builder.registerSingleton(A, () => 'hello');
    const container = builder.build();
    container.dispose();

    expect(() => container.resolve(A)).toThrow(ContainerDisposedError);
  });

  it('container rejects createScope after disposal', () => {
    const builder = new ContainerBuilder();
    const container = builder.build();
    container.dispose();

    expect(() => container.createScope()).toThrow(ContainerDisposedError);
  });

  it('aggregates disposal errors', () => {
    const A = createToken<Disposable>('a');
    const B = createToken<Disposable>('b');

    const builder = new ContainerBuilder();
    builder.registerScoped(A, () => ({
      dispose: () => { throw new Error('fail a'); },
    }));
    builder.registerScoped(B, () => ({
      dispose: () => { throw new Error('fail b'); },
    }));

    const container = builder.build();
    container.resolve(A);
    container.resolve(B);

    expect(() => container.dispose()).toThrow(AggregateDisposalError);
  });

  it('continues disposal after individual failure', () => {
    const A = createToken<Disposable>('a');
    const B = createToken<Disposable>('b');

    const builder = new ContainerBuilder();
    const disposed: string[] = [];

    builder.registerScoped(A, () => ({
      dispose: () => {
        disposed.push('a');
        throw new Error('fail a');
      },
    }));
    builder.registerScoped(B, () => ({
      dispose: () => { disposed.push('b'); },
    }));

    const container = builder.build();
    container.resolve(A);
    container.resolve(B);

    try {
      container.dispose();
    } catch {
      // expected
    }

    expect(disposed).toEqual(['b', 'a']);
  });

  it('aggregate error contains individual failures', () => {
    const A = createToken<Disposable>('a');
    const B = createToken<Disposable>('b');

    const builder = new ContainerBuilder();
    builder.registerScoped(A, () => ({
      dispose: () => { throw new Error('fail a'); },
    }));
    builder.registerScoped(B, () => ({
      dispose: () => { throw new Error('fail b'); },
    }));

    const container = builder.build();
    container.resolve(A);
    container.resolve(B);

    try {
      container.dispose();
      fail('Should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(AggregateDisposalError);
      const aggregate = err as AggregateDisposalError;
      expect(aggregate.errors).toHaveLength(2);
      expect(aggregate.errors[0]?.message).toBe('fail b');
      expect(aggregate.errors[1]?.message).toBe('fail a');
    }
  });
});
