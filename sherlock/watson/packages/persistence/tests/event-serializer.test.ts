import { EventFactory, EventType } from '@archetron/watson-events';
import { JsonEventSerializer, PersistenceRecord } from '../src/index.js';
import { timestampToIso } from '../src/event-serializer.js';

describe('JsonEventSerializer', () => {
  let serializer: JsonEventSerializer;
  let factory: EventFactory;

  beforeEach(() => {
    serializer = new JsonEventSerializer();
    factory = new EventFactory();
  });

  it('serializes a valid record', () => {
    const event = factory.createEvent('test.event' as EventType, { key: 'value' });
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);

    expect(typeof result).toBe('string');
    expect(result.length).toBeGreaterThan(0);
  });

  it('produces valid JSON', () => {
    const event = factory.createEvent('test.event' as EventType, { key: 'value' });
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);

    expect(() => JSON.parse(result)).not.toThrow();
  });

  it('preserves metadata in serialized output', () => {
    const event = factory.createEvent('test.event' as EventType, { key: 'value' });
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);
    const parsed = JSON.parse(result);

    expect(parsed.sequence).toBe(1);
    expect(parsed.event.metadata.id).toBe(event.metadata.id);
    expect(parsed.event.metadata.type).toBe('test.event');
    expect(parsed.event.metadata.version).toBe(1);
    expect(parsed.event.metadata.source).toBe('unknown');
  });

  it('preserves payload in serialized output', () => {
    const event = factory.createEvent('test.event' as EventType, { name: 'hello', count: 42 });
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);
    const parsed = JSON.parse(result);

    expect(parsed.event.payload).toEqual({ name: 'hello', count: 42 });
  });

  it('preserves nested payload', () => {
    const payload = { user: { name: 'alice', roles: ['admin'] } };
    const event = factory.createEvent('test.event' as EventType, payload);
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);
    const parsed = JSON.parse(result);

    expect(parsed.event.payload).toEqual(payload);
  });

  it('serializes timestamp as ISO string', () => {
    const event = factory.createEvent('test.event' as EventType, {});
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);
    const parsed = JSON.parse(result);

    expect(typeof parsed.event.metadata.timestamp).toBe('string');
    expect(new Date(parsed.event.metadata.timestamp).toISOString()).toBe(
      parsed.event.metadata.timestamp,
    );
  });

  it('serializes correlationId and causationId correctly', () => {
    const first = factory.createEvent('first' as EventType, {});
    const second = factory.createEvent(
      'second' as EventType,
      {},
      { correlationId: first.metadata.id, causationId: first.metadata.id },
    );
    const record: PersistenceRecord = { sequence: 2, event: second };
    const result = serializer.serialize(record);
    const parsed = JSON.parse(result);

    expect(parsed.event.metadata.correlationId).toBe(first.metadata.id);
    expect(parsed.event.metadata.causationId).toBe(first.metadata.id);
  });

  it('serializes null correlationId', () => {
    const event = factory.createEvent('test.event' as EventType, {});
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);
    const parsed = JSON.parse(result);

    expect(parsed.event.metadata.correlationId).toBeNull();
    expect(parsed.event.metadata.causationId).toBeNull();
  });

  it('uses canonical key ordering', () => {
    const event = factory.createEvent('test.event' as EventType, { z: 1, a: 2 });
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);

    const parsed = JSON.parse(result);
    const keys = Object.keys(parsed.event.payload);
    expect(keys).toEqual(['a', 'z']);
  });

  it('contains no newline characters', () => {
    const event = factory.createEvent('test.event' as EventType, { nested: { a: { b: 1 } } });
    const record: PersistenceRecord = { sequence: 1, event };
    const result = serializer.serialize(record);

    expect(result).not.toContain('\n');
  });

  it('identical records produce identical output', () => {
    const event = factory.createEvent('test.event' as EventType, { x: 1 });
    const record1: PersistenceRecord = { sequence: 1, event };
    const record2: PersistenceRecord = { sequence: 1, event };

    expect(serializer.serialize(record1)).toBe(serializer.serialize(record2));
  });

  it('does not mutate the input record', () => {
    const event = factory.createEvent('test.event' as EventType, { value: 42 });
    const record: PersistenceRecord = { sequence: 1, event };
    const before = JSON.stringify(event);
    serializer.serialize(record);
    const after = JSON.stringify(event);
    expect(after).toBe(before);
  });
});

describe('timestampToIso', () => {
  it('converts number to ISO string', () => {
    const ts = 1722000000000;
    const result = timestampToIso(ts);
    expect(typeof result).toBe('string');
    expect(new Date(result).getTime()).toBe(ts);
  });
});
