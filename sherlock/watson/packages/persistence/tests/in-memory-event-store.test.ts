import { EventFactory, EventType } from '@archetron/watson-events';
import { InMemoryEventStore, DuplicateEventError } from '../src/index.js';

describe('InMemoryEventStore', () => {
  let store: InMemoryEventStore;
  let factory: EventFactory;

  beforeEach(() => {
    store = new InMemoryEventStore();
    factory = new EventFactory();
  });

  it('loadAll returns empty array for empty store', async () => {
    const events = await store.loadAll();
    expect(events).toEqual([]);
  });

  it('append stores an event', async () => {
    const event = factory.createEvent('test.event' as EventType, { value: 1 });
    await store.append(event);

    const loaded = await store.load(event.metadata.id);
    expect(loaded).toBeDefined();
    expect(loaded?.metadata.id).toBe(event.metadata.id);
  });

  it('loadAllRecords returns records with sequence numbers', async () => {
    const e1 = factory.createEvent('a' as EventType, { seq: 1 });
    const e2 = factory.createEvent('b' as EventType, { seq: 2 });

    await store.append(e1);
    await store.append(e2);

    const records = await store.loadAllRecords();
    expect(records).toHaveLength(2);
    expect(records[0]?.sequence).toBe(1);
    expect(records[0]?.event.metadata.id).toBe(e1.metadata.id);
    expect(records[1]?.sequence).toBe(2);
    expect(records[1]?.event.metadata.id).toBe(e2.metadata.id);
  });

  it('multiple events preserve append order', async () => {
    const e1 = factory.createEvent('a' as EventType, { seq: 1 });
    const e2 = factory.createEvent('b' as EventType, { seq: 2 });
    const e3 = factory.createEvent('c' as EventType, { seq: 3 });

    await store.append(e1);
    await store.append(e2);
    await store.append(e3);

    const all = await store.loadAll();
    expect(all.map((e) => e.payload)).toEqual([{ seq: 1 }, { seq: 2 }, { seq: 3 }]);
  });

  it('rejects duplicate event IDs', async () => {
    const event = factory.createEvent('test.event' as EventType, {});
    await store.append(event);
    await expect(store.append(event)).rejects.toThrow(DuplicateEventError);
  });

  it('exists returns true for stored events', async () => {
    const event = factory.createEvent('test.event' as EventType, {});
    await store.append(event);

    expect(await store.exists(event.metadata.id)).toBe(true);
  });

  it('exists returns false for unknown events', async () => {
    const event = factory.createEvent('test.event' as EventType, {});
    expect(await store.exists(event.metadata.id)).toBe(false);
  });

  it('load returns null for unknown event', async () => {
    const event = factory.createEvent('test.event' as EventType, {});
    const loaded = await store.load(event.metadata.id);
    expect(loaded).toBeNull();
  });

  it('separate instances do not share state', async () => {
    const store1 = new InMemoryEventStore();
    const store2 = new InMemoryEventStore();

    const event = factory.createEvent('test.event' as EventType, {});
    await store1.append(event);

    expect(await store2.exists(event.metadata.id)).toBe(false);
  });

  it('concurrent appends do not lose events', async () => {
    const events = Array.from({ length: 10 }, (_, i) =>
      factory.createEvent(`event.${i}` as EventType, { index: i }),
    );

    await Promise.all(events.map((e) => store.append(e)));

    const all = await store.loadAll();
    expect(all).toHaveLength(10);
  });

  it('concurrent appends preserve sequential sequence numbers without gaps', async () => {
    const events = Array.from({ length: 50 }, (_, i) =>
      factory.createEvent(`event.${i}` as EventType, { index: i }),
    );

    await Promise.all(events.map((e) => store.append(e)));

    const records = await store.loadAllRecords();
    expect(records).toHaveLength(50);
    for (let i = 0; i < records.length; i++) {
      expect(records[i]!.sequence).toBe(i + 1);
    }
  });

  it('replay integrity preserves event payloads and order', async () => {
    const e1 = factory.createEvent('a' as EventType, { seq: 1 });
    const e2 = factory.createEvent('b' as EventType, { seq: 2 });
    const e3 = factory.createEvent('c' as EventType, { seq: 3 });

    await store.append(e1);
    await store.append(e2);
    await store.append(e3);

    const all = await store.loadAll();
    expect(all).toHaveLength(3);
    expect(all[0]?.payload).toEqual({ seq: 1 });
    expect(all[1]?.payload).toEqual({ seq: 2 });
    expect(all[2]?.payload).toEqual({ seq: 3 });
    expect(all[0]?.metadata.id).toBe(e1.metadata.id);
    expect(all[1]?.metadata.id).toBe(e2.metadata.id);
    expect(all[2]?.metadata.id).toBe(e3.metadata.id);
  });

  it('loadAll returns readonly array (events are immutable)', async () => {
    const event = factory.createEvent('test.event' as EventType, { value: 42 });
    await store.append(event);

    const all = await store.loadAll();
    const event2 = factory.createEvent('test.event' as EventType, { value: 99 });
    expect(() => {
      all.push(event2);
    }).toThrow(TypeError);
  });
});
