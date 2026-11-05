import { InMemoryEventBus, EventSubscriber, type EventDispatchContext } from '../src/index.js';
import { EventFactory, EventType } from '@archetron/watson-events';
import { NoopLogger } from '@archetron/watson-logging';

class TestClock {
  private _now = 5000;
  now(): number { return this._now; }
}

class TestIdGenerator {
  private _counter = 0;
  generate(): string { return `dispatch-${this._counter++}`; }
}

const mockServiceProvider = {
  resolve: (token: unknown) => {
    if (token === 'mock') return 'resolved-value';
    throw new Error('unknown token');
  },
  get: (token: unknown) => {
    return token === 'mock' ? 'resolved-value' : null;
  },
};

function createBus(): InMemoryEventBus {
  return new InMemoryEventBus({
    clock: new TestClock(),
    idGenerator: new TestIdGenerator(),
    logger: new NoopLogger(),
    serviceProvider: mockServiceProvider,
  });
}

describe('dispatch context', () => {
  it('provides publishTime from clock', async () => {
    const bus = createBus();
    const factory = new EventFactory();
    let capturedTime = 0;

    const subscriber: EventSubscriber = {
      async handle(_event, context: EventDispatchContext) {
        capturedTime = context.publishTime;
      },
    };

    bus.subscribe(subscriber);
    await bus.publish(factory.createEvent('test.event' as EventType, {}));

    expect(capturedTime).toBe(5000);
  });

  it('provides a unique dispatchId per publish', async () => {
    const bus = createBus();
    const factory = new EventFactory();
    const ids: string[] = [];

    const subscriber: EventSubscriber = {
      async handle(_event, context: EventDispatchContext) {
        ids.push(context.dispatchId);
      },
    };

    bus.subscribe(subscriber);
    await bus.publish(factory.createEvent('test.event' as EventType, {}));
    await bus.publish(factory.createEvent('test.event' as EventType, {}));

    expect(ids).toHaveLength(2);
    expect(ids[0]).not.toBe(ids[1]);
  });

  it('provides logger to subscribers', async () => {
    const bus = createBus();
    const factory = new EventFactory();
    let context: EventDispatchContext | undefined;

    const subscriber: EventSubscriber = {
      async handle(_event, ctx: EventDispatchContext) {
        context = ctx;
      },
    };

    bus.subscribe(subscriber);
    await bus.publish(factory.createEvent('test.event' as EventType, {}));

    expect(context?.logger).toBeDefined();
    expect(context?.logger).toBeInstanceOf(NoopLogger);
  });
});
