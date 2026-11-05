import { InMemoryEventBus, EventSubscriber } from '../src/index.js';
import { EventFactory, EventType } from '@archetron/watson-events';
import { NoopLogger } from '@archetron/watson-logging';

class TestClock {
  private _now = 1000;
  now(): number { return this._now; }
}

class TestIdGenerator {
  private _counter = 0;
  generate(): string { return `id-${this._counter++}`; }
}

const mockServiceProvider = {
  resolve: () => { throw new Error('not implemented'); },
};

function createBus(): InMemoryEventBus {
  return new InMemoryEventBus({
    clock: new TestClock(),
    idGenerator: new TestIdGenerator(),
    logger: new NoopLogger(),
    serviceProvider: mockServiceProvider,
  });
}

describe('priority', () => {
  it('executes higher priority subscribers first', async () => {
    const bus = createBus();
    const factory = new EventFactory();
    const order: number[] = [];

    const lowSubscriber: EventSubscriber = {
      async handle() { order.push(1); },
    };
    const highSubscriber: EventSubscriber = {
      async handle() { order.push(2); },
    };

    bus.subscribe(lowSubscriber, undefined, 0);
    bus.subscribe(highSubscriber, undefined, 10);

    await bus.publish(factory.createEvent('test.event' as EventType, {}));
    expect(order).toEqual([2, 1]);
  });
});
