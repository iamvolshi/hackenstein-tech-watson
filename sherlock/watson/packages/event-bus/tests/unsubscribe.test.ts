import { InMemoryEventBus, EventSubscriber } from '../src/index.js';
import { EventFactory, EventType } from '@archetron/watson-events';
import { NoopLogger } from '@archetron/watson-logging';

class TestClock {
  private _now = 1000;
  now(): number { return this._now; }
}

class TestIdGenerator {
  generate(): string { return 'id'; }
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

describe('unsubscribe', () => {
  it('stops delivery after unsubscribe', async () => {
    const bus = createBus();
    const factory = new EventFactory();
    const handled: string[] = [];

    const subscriber: EventSubscriber = {
      async handle(event) {
        handled.push(event.metadata.type);
      },
    };

    const handle = bus.subscribe(subscriber);
    handle.unsubscribe();

    await bus.publish(factory.createEvent('test.event' as EventType, {}));
    expect(handled).toHaveLength(0);
  });
});
