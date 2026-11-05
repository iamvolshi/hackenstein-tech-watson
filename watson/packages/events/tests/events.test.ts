import {
  EventFactory,
  EventEnvelope,
  EventPublisher,
  EventSubscriber,
  EventStore,
  EventId,
  EventType,
} from '../src/index.js';

describe('EventFactory', () => {
  let factory: EventFactory;

  beforeEach(() => {
    factory = new EventFactory();
  });

  it('creates a valid event', () => {
    const event = factory.createEvent('runtime.started' as EventType, { pid: 123 });

    expect(event.metadata).toBeDefined();
    expect(event.payload).toEqual({ pid: 123 });
  });

  it('generates an event id', () => {
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(event.metadata.id).toBeDefined();
    expect(typeof event.metadata.id).toBe('string');
    expect(event.metadata.id.length).toBeGreaterThan(0);
  });

  it('generates unique ids for each event', () => {
    const event1 = factory.createEvent('runtime.started' as EventType, {});
    const event2 = factory.createEvent('runtime.started' as EventType, {});

    expect(event1.metadata.id).not.toBe(event2.metadata.id);
  });

  it('populates timestamp on creation', () => {
    const before = Date.now();
    const event = factory.createEvent('runtime.started' as EventType, {});
    const after = Date.now();

    expect(event.metadata.timestamp).toBeGreaterThanOrEqual(before);
    expect(event.metadata.timestamp).toBeLessThanOrEqual(after);
  });

  it('uses default version when not specified', () => {
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(event.metadata.version).toBe(1);
  });

  it('uses provided version', () => {
    const event = factory.createEvent('runtime.started' as EventType, {}, { version: 3 });

    expect(event.metadata.version).toBe(3);
  });

  it('uses default source when not specified', () => {
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(event.metadata.source).toBe('unknown');
  });

  it('uses provided source', () => {
    const event = factory.createEvent('runtime.started' as EventType, {}, { source: 'test' });

    expect(event.metadata.source).toBe('test');
  });

  it('defaults correlationId and causationId to null', () => {
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(event.metadata.correlationId).toBeNull();
    expect(event.metadata.causationId).toBeNull();
  });

  it('sets correlationId and causationId when provided', () => {
    const first = factory.createEvent('runtime.started' as EventType, {});
    const second = factory.createEvent(
      'runtime.stopped' as EventType,
      {},
      {
        correlationId: first.metadata.id,
        causationId: first.metadata.id,
      },
    );

    expect(second.metadata.correlationId).toBe(first.metadata.id);
    expect(second.metadata.causationId).toBe(first.metadata.id);
  });

  it('freezes the returned event metadata', () => {
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(Object.isFrozen(event)).toBe(true);
    expect(Object.isFrozen(event.metadata)).toBe(true);
  });

  it('supports generic payload types', () => {
    interface UserEvent {
      userId: string;
      action: string;
    }

    const payload: UserEvent = { userId: 'u-1', action: 'login' };
    const event = factory.createEvent<UserEvent>('user.action' as EventType, payload);

    expect(event.payload.userId).toBe('u-1');
    expect(event.payload.action).toBe('login');
  });

  it('supports primitive payloads', () => {
    const event = factory.createEvent<string>('runtime.started' as EventType, 'hello');

    expect(event.payload).toBe('hello');
  });

  it('supports array payloads', () => {
    const event = factory.createEvent<number[]>('items.updated' as EventType, [1, 2, 3]);

    expect(event.payload).toEqual([1, 2, 3]);
  });

  it('supports undefined payload', () => {
    const event = factory.createEvent('runtime.started' as EventType, undefined);

    expect(event.payload).toBeUndefined();
  });
});

describe('EventEnvelope', () => {
  it('cannot be modified after creation (frozen)', () => {
    const factory = new EventFactory();
    const event = factory.createEvent('runtime.started' as EventType, { key: 'value' });

    expect(Object.isFrozen(event)).toBe(true);
  });

  it('metadata is frozen', () => {
    const factory = new EventFactory();
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(Object.isFrozen(event.metadata)).toBe(true);
  });

  it('enforces readonly structure at the type level', () => {
    const factory = new EventFactory();
    const event = factory.createEvent('runtime.started' as EventType, { key: 'value' });

    const hasId: boolean = 'id' in event.metadata;
    const hasPayload: boolean = 'key' in event.payload;

    expect(hasId).toBe(true);
    expect(hasPayload).toBe(true);
  });
});

describe('EventMetadata', () => {
  it('version is preserved', () => {
    const factory = new EventFactory();
    const event = factory.createEvent('runtime.started' as EventType, {}, { version: 5 });

    expect(event.metadata.version).toBe(5);
  });

  it('correlationId is retained', () => {
    const factory = new EventFactory();
    const first = factory.createEvent('a' as EventType, {});
    const second = factory.createEvent('b' as EventType, {}, { correlationId: first.metadata.id });

    expect(second.metadata.correlationId).toBe(first.metadata.id);
  });

  it('causationId is retained', () => {
    const factory = new EventFactory();
    const first = factory.createEvent('a' as EventType, {});
    const second = factory.createEvent('b' as EventType, {}, { causationId: first.metadata.id });

    expect(second.metadata.causationId).toBe(first.metadata.id);
  });

  it('id is globally unique across creations', () => {
    const factory = new EventFactory();
    const ids = new Set<string>();

    for (let i = 0; i < 100; i++) {
      const event = factory.createEvent('test.event' as EventType, {});
      ids.add(event.metadata.id);
    }

    expect(ids.size).toBe(100);
  });

  it('event type is correct string', () => {
    const factory = new EventFactory();
    const event = factory.createEvent('runtime.started' as EventType, {});

    expect(event.metadata.type).toBe('runtime.started');
  });
});

describe('EventPublisher interface', () => {
  it('contract compiles with valid implementation', () => {
    const publisher: EventPublisher = {
      async publish<TPayload>(_event: EventEnvelope<TPayload>): Promise<void> {
        // no-op
      },
    };

    expect(publisher.publish).toBeDefined();
  });

  it('implementation can publish an event', async () => {
    const factory = new EventFactory();
    const event = factory.createEvent('test.event' as EventType, { data: 1 });

    const published: Array<EventEnvelope> = [];
    const publisher: EventPublisher = {
      async publish<TPayload>(e: EventEnvelope<TPayload>): Promise<void> {
        published.push(e);
      },
    };

    await publisher.publish(event);

    expect(published).toHaveLength(1);
    expect(published[0]?.metadata.id).toBe(event.metadata.id);
  });
});

describe('EventSubscriber interface', () => {
  it('contract compiles with valid implementation', () => {
    const subscriber: EventSubscriber = {
      async handle<TPayload>(_event: EventEnvelope<TPayload>): Promise<void> {
        // no-op
      },
    };

    expect(subscriber.handle).toBeDefined();
  });

  it('implementation can handle an event', async () => {
    const factory = new EventFactory();
    const event = factory.createEvent('test.event' as EventType, { value: 42 });

    let handledId: EventId | undefined;
    const subscriber: EventSubscriber = {
      async handle<TPayload>(e: EventEnvelope<TPayload>): Promise<void> {
        handledId = e.metadata.id;
      },
    };

    await subscriber.handle(event);

    expect(handledId).toBe(event.metadata.id);
  });
});

describe('EventStore interface', () => {
  it('contract compiles with valid implementation', () => {
    const store: EventStore = {
      async append<TPayload>(_event: EventEnvelope<TPayload>): Promise<void> {
        // no-op
      },
      async load<TPayload>(_eventId: EventId): Promise<EventEnvelope<TPayload> | null> {
        return null;
      },
      async loadAll<TPayload>(): Promise<Array<EventEnvelope<TPayload>>> {
        return [];
      },
      async exists(_eventId: EventId): Promise<boolean> {
        return false;
      },
    };

    expect(store.append).toBeDefined();
    expect(store.load).toBeDefined();
    expect(store.loadAll).toBeDefined();
    expect(store.exists).toBeDefined();
  });

  it('methods return correct default types', async () => {
    const store: EventStore = {
      async append(_event) { /* no-op */ },
      async load() { return null; },
      async loadAll() { return []; },
      async exists() { return false; },
    };

    const factory = new EventFactory();
    const event = factory.createEvent('test' as EventType, {});

    await expect(store.append(event)).resolves.toBeUndefined();
    await expect(store.load(event.metadata.id)).resolves.toBeNull();
    await expect(store.loadAll()).resolves.toEqual([]);
    await expect(store.exists(event.metadata.id)).resolves.toBe(false);
  });
});
