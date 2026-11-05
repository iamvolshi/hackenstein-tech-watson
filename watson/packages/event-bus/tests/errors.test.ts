import {
  InMemoryEventBus,
  EventSubscriber,
  EventBusDisposedError,
  AggregateSubscriberError,
} from '../src/index.js';
import { EventFactory, EventType } from '@archetron/watson-events';
import { NoopLogger } from '@archetron/watson-logging';

class TestClock {
  now(): number { return 1000; }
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

describe('errors', () => {
  it('throws EventBusDisposedError on publish after dispose', async () => {
    const bus = createBus();
    const factory = new EventFactory();

    bus.dispose();
    await expect(
      bus.publish(factory.createEvent('test.event' as EventType, {})),
    ).rejects.toThrow(EventBusDisposedError);
  });

  it('throws AggregateSubscriberError when subscriber fails', async () => {
    const bus = createBus();
    const factory = new EventFactory();

    const failingSubscriber: EventSubscriber = {
      async handle() {
        throw new Error('subscriber failure');
      },
    };

    bus.subscribe(failingSubscriber);

    await expect(
      bus.publish(factory.createEvent('test.event' as EventType, {})),
    ).rejects.toThrow(AggregateSubscriberError);
  });

  it('collects multiple subscriber errors', async () => {
    const bus = createBus();
    const factory = new EventFactory();

    const failingSubscriberA: EventSubscriber = {
      async handle() { throw new Error('error A'); },
    };
    const failingSubscriberB: EventSubscriber = {
      async handle() { throw new Error('error B'); },
    };

    bus.subscribe(failingSubscriberA);
    bus.subscribe(failingSubscriberB);

    try {
      await bus.publish(factory.createEvent('test.event' as EventType, {}));
      expect('should not reach here').toBe(false);
    } catch (err) {
      expect(err).toBeInstanceOf(AggregateSubscriberError);
      if (err instanceof AggregateSubscriberError) {
        expect(err.errors).toHaveLength(2);
        expect(err.errors[0]?.cause.message).toBe('error A');
      }
    }
  });
});
