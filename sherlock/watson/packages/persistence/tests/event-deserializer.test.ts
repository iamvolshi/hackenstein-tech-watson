import { EventFactory, EventType } from '@archetron/watson-events';
import { JsonEventSerializer, JsonEventDeserializer, PersistenceRecord } from '../src/index.js';
import { EventDeserializationError } from '../src/errors.js';

describe('JsonEventDeserializer', () => {
  let serializer: JsonEventSerializer;
  let deserializer: JsonEventDeserializer;
  let factory: EventFactory;

  beforeEach(() => {
    serializer = new JsonEventSerializer();
    deserializer = new JsonEventDeserializer();
    factory = new EventFactory();
  });

  function serializeRecord(payload: unknown, sequence = 1): string {
    const event = factory.createEvent('test.event' as EventType, payload);
    const record: PersistenceRecord = { sequence, event };
    return serializer.serialize(record);
  }

  it('deserializes a valid record', () => {
    const line = serializeRecord({ key: 'value' });
    const result = deserializer.deserialize(line);

    expect(result.sequence).toBe(1);
    expect(result.event.metadata.type).toBe('test.event');
  });

  it('preserves original event ID', () => {
    const event = factory.createEvent('test.event' as EventType, {});
    const record: PersistenceRecord = { sequence: 1, event };
    const line = serializer.serialize(record);
    const result = deserializer.deserialize(line);

    expect(result.event.metadata.id).toBe(event.metadata.id);
  });

  it('preserves original timestamp', () => {
    const event = factory.createEvent('test.event' as EventType, {});
    const record: PersistenceRecord = { sequence: 1, event };
    const line = serializer.serialize(record);
    const result = deserializer.deserialize(line);

    expect(result.event.metadata.timestamp).toBe(event.metadata.timestamp);
  });

  it('preserves nested payload', () => {
    const payload = { user: { name: 'bob', tags: [1, 2, 3] } };
    const line = serializeRecord(payload);
    const result = deserializer.deserialize(line);

    expect(result.event.payload).toEqual(payload);
  });

  it('preserves correlationId and causationId', () => {
    const first = factory.createEvent('first' as EventType, {});
    const second = factory.createEvent(
      'second' as EventType,
      {},
      { correlationId: first.metadata.id, causationId: first.metadata.id },
    );
    const record: PersistenceRecord = { sequence: 2, event: second };
    const line = serializer.serialize(record);
    const result = deserializer.deserialize(line);

    expect(result.event.metadata.correlationId).toBe(first.metadata.id);
    expect(result.event.metadata.causationId).toBe(first.metadata.id);
  });

  it('returns frozen records', () => {
    const line = serializeRecord({ key: 'value' });
    const result = deserializer.deserialize(line);

    expect(Object.isFrozen(result)).toBe(true);
    expect(Object.isFrozen(result.event)).toBe(true);
    expect(Object.isFrozen(result.event.metadata)).toBe(true);
  });

  it('returns recursively frozen payload', () => {
    const line = serializeRecord({ nested: { deep: { value: 1 } } });
    const result = deserializer.deserialize(line);

    const payload = result.event.payload as Record<string, Record<string, Record<string, number>>>;
    expect(Object.isFrozen(payload)).toBe(true);
    expect(Object.isFrozen(payload.nested)).toBe(true);
    expect(Object.isFrozen(payload.nested.deep)).toBe(true);
  });

  it('rejects malformed JSON', () => {
    expect(() => deserializer.deserialize('not json')).toThrow(EventDeserializationError);
  });

  it('rejects empty string', () => {
    expect(() => deserializer.deserialize('')).toThrow(EventDeserializationError);
  });

  it('rejects JSON array', () => {
    expect(() => deserializer.deserialize('[1,2,3]')).toThrow(EventDeserializationError);
  });

  it('rejects missing sequence', () => {
    const line = JSON.stringify({ event: {} });
    expect(() => deserializer.deserialize(line)).toThrow(EventDeserializationError);
  });

  it('rejects sequence=0', () => {
    const line = serializeRecord({});
    const parsed = JSON.parse(line);
    parsed.sequence = 0;
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects negative sequence', () => {
    const line = serializeRecord({});
    const parsed = JSON.parse(line);
    parsed.sequence = -1;
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects missing event', () => {
    const line = JSON.stringify({ sequence: 1 });
    expect(() => deserializer.deserialize(line)).toThrow(EventDeserializationError);
  });

  it('rejects missing metadata', () => {
    const line = JSON.stringify({ sequence: 1, event: {} });
    expect(() => deserializer.deserialize(line)).toThrow(EventDeserializationError);
  });

  it('rejects empty event ID', () => {
    const base = serializeRecord({});
    const parsed = JSON.parse(base);
    parsed.event.metadata.id = '';
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects empty event type', () => {
    const base = serializeRecord({});
    const parsed = JSON.parse(base);
    parsed.event.metadata.type = '';
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects version=0', () => {
    const base = serializeRecord({});
    const parsed = JSON.parse(base);
    parsed.event.metadata.version = 0;
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects invalid timestamp', () => {
    const base = serializeRecord({});
    const parsed = JSON.parse(base);
    parsed.event.metadata.timestamp = 'not-a-date';
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects empty source', () => {
    const base = serializeRecord({});
    const parsed = JSON.parse(base);
    parsed.event.metadata.source = '';
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });

  it('rejects invalid correlationId', () => {
    const base = serializeRecord({});
    const parsed = JSON.parse(base);
    parsed.event.metadata.correlationId = 123;
    expect(() => deserializer.deserialize(JSON.stringify(parsed))).toThrow(
      EventDeserializationError,
    );
  });
});
