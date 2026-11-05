import { InMemoryEventBus, EventSubscriber, TypeFilter } from '../src/index.js';
import { NoopLogger } from '@archetron/watson-logging';

class TestClock {
  private _now = 1000;
  now(): number { return this._now; }
  advance(ms: number): void { this._now += ms; }
}

class TestIdGenerator {
  private _counter = 0;
  generate(): string { return `id-${this._counter++}`; }
}

const mockServiceProvider = {
  resolve: () => { throw new Error('not implemented'); },
};

function createBus(): { bus: InMemoryEventBus; clock: TestClock } {
  const clock = new TestClock();
  const bus = new InMemoryEventBus({
    clock,
    idGenerator: new TestIdGenerator(),
    logger: new NoopLogger(),
    serviceProvider: mockServiceProvider,
  });
  return { bus, clock };
}

describe('subscription', () => {
  it('subscribes a subscriber to all events by default', () => {
    const { bus } = createBus();
    const subscriber: EventSubscriber = {
      async handle() { /* no-op */ },
    };
    const handle = bus.subscribe(subscriber);
    expect(handle).toBeDefined();
    expect(handle.isActive).toBeDefined();
    expect(handle.unsubscribe).toBeDefined();
  });

  it('subscribes with a filter', () => {
    const { bus } = createBus();
    const subscriber: EventSubscriber = {
      async handle() { /* no-op */ },
    };
    const handle = bus.subscribe(subscriber, new TypeFilter('test.event'));
    expect(handle).toBeDefined();
    handle.unsubscribe();
  });

  it('subscribes with priority', () => {
    const { bus } = createBus();
    const subscriber: EventSubscriber = {
      async handle() { /* no-op */ },
    };
    const handle = bus.subscribe(subscriber, undefined, 10);
    expect(handle).toBeDefined();
    handle.unsubscribe();
  });

  it('isActive returns true for an active subscription', () => {
    const { bus } = createBus();
    const subscriber: EventSubscriber = {
      async handle() { /* no-op */ },
    };
    const handle = bus.subscribe(subscriber);
    expect(handle.isActive()).toBe(true);
    handle.unsubscribe();
  });

  it('isActive returns false after unsubscribe', () => {
    const { bus } = createBus();
    const subscriber: EventSubscriber = {
      async handle() { /* no-op */ },
    };
    const handle = bus.subscribe(subscriber);
    expect(handle.isActive()).toBe(true);
    handle.unsubscribe();
    expect(handle.isActive()).toBe(false);
  });

  it('isActive for one subscription does not affect another', () => {
    const { bus } = createBus();
    const subscriber1: EventSubscriber = { async handle() { /* no-op */ } };
    const subscriber2: EventSubscriber = { async handle() { /* no-op */ } };

    const handle1 = bus.subscribe(subscriber1);
    const handle2 = bus.subscribe(subscriber2);

    expect(handle1.isActive()).toBe(true);
    expect(handle2.isActive()).toBe(true);

    handle1.unsubscribe();
    expect(handle1.isActive()).toBe(false);
    expect(handle2.isActive()).toBe(true);

    handle2.unsubscribe();
    expect(handle1.isActive()).toBe(false);
    expect(handle2.isActive()).toBe(false);
  });

  it('isActive returns false after bus is disposed', () => {
    const { bus } = createBus();
    const subscriber: EventSubscriber = {
      async handle() { /* no-op */ },
    };
    const handle = bus.subscribe(subscriber);
    expect(handle.isActive()).toBe(true);
    bus.dispose();
    expect(handle.isActive()).toBe(false);
  });
});
