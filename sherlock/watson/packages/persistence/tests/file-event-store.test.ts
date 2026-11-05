import { mkdtemp, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { EventFactory, EventType } from '@archetron/watson-events';
import {
  FileEventStore,
  JsonEventSerializer,
  JsonEventDeserializer,
  NodeFileSystemAdapter,
  DuplicateEventError,
  CorruptedEventStoreError,
} from '../src/index.js';

describe('FileEventStore', () => {
  let tmpDir: string;
  let store: FileEventStore;
  let factory: EventFactory;

  async function createStore(fileName = 'events.jsonl'): Promise<FileEventStore> {
    const s = new FileEventStore({
      filePath: join(tmpDir, fileName),
      fileSystem: new NodeFileSystemAdapter(),
      serializer: new JsonEventSerializer(),
      deserializer: new JsonEventDeserializer(),
    });
    await s.initialize();
    return s;
  }

  beforeEach(async () => {
    tmpDir = await mkdtemp(join(tmpdir(), 'watson-test-'));
    factory = new EventFactory();
  });

  afterEach(async () => {
    await rm(tmpDir, { recursive: true, force: true });
  });

  describe('initialization', () => {
    it('creates missing directory', async () => {
      const nested = join(tmpDir, 'sub', 'nested');
      const s = new FileEventStore({
        filePath: join(nested, 'store.jsonl'),
        fileSystem: new NodeFileSystemAdapter(),
        serializer: new JsonEventSerializer(),
        deserializer: new JsonEventDeserializer(),
      });
      await expect(s.initialize()).resolves.toBeUndefined();
    });

    it('creates missing file', async () => {
      store = await createStore();
      const events = await store.loadAll();
      expect(events).toEqual([]);
    });

    it('initialization is idempotent', async () => {
      store = await createStore();
      await expect(store.initialize()).resolves.toBeUndefined();
    });

    it('accepts existing empty file', async () => {
      store = await createStore();
      const events = await store.loadAll();
      expect(events).toEqual([]);
    });
  });

  describe('append', () => {
    it('appends an event', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, { key: 'value' });
      await store.append(event);

      const loaded = await store.load(event.metadata.id);
      expect(loaded).toBeDefined();
      expect(loaded?.metadata.id).toBe(event.metadata.id);
    });

    it('loadAllRecords returns records with sequence numbers', async () => {
      store = await createStore();
      const e1 = factory.createEvent('e1' as EventType, { seq: 1 });
      const e2 = factory.createEvent('e2' as EventType, { seq: 2 });

      await store.append(e1);
      await store.append(e2);

      const records = await store.loadAllRecords();
      expect(records).toHaveLength(2);
      expect(records[0]?.sequence).toBe(1);
      expect(records[0]?.event.metadata.id).toBe(e1.metadata.id);
      expect(records[1]?.sequence).toBe(2);
      expect(records[1]?.event.metadata.id).toBe(e2.metadata.id);
    });

    it('multiple appends preserve order', async () => {
      store = await createStore();
      const e1 = factory.createEvent('e1' as EventType, { seq: 1 });
      const e2 = factory.createEvent('e2' as EventType, { seq: 2 });
      const e3 = factory.createEvent('e3' as EventType, { seq: 3 });

      await store.append(e1);
      await store.append(e2);
      await store.append(e3);

      const all = await store.loadAll();
      expect(all).toHaveLength(3);
      expect(all[0]?.payload).toEqual({ seq: 1 });
      expect(all[1]?.payload).toEqual({ seq: 2 });
      expect(all[2]?.payload).toEqual({ seq: 3 });
    });

    it('rejects duplicate event IDs', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, {});
      await store.append(event);
      await expect(store.append(event)).rejects.toThrow(DuplicateEventError);
    });

    it('persists events across store instances', async () => {
      const filePath = join(tmpDir, 'persist.jsonl');
      const opts = {
        filePath,
        fileSystem: new NodeFileSystemAdapter(),
        serializer: new JsonEventSerializer(),
        deserializer: new JsonEventDeserializer(),
      };

      const s1 = new FileEventStore(opts);
      await s1.initialize();
      const event = factory.createEvent('persist.test' as EventType, { data: 'hello' });
      await s1.append(event);

      const s2 = new FileEventStore(opts);
      await s2.initialize();
      const loaded = await s2.load(event.metadata.id);
      expect(loaded).toBeDefined();
      expect(loaded?.metadata.id).toBe(event.metadata.id);
      expect(loaded?.payload).toEqual({ data: 'hello' });
    });
  });

  describe('exists', () => {
    it('returns true for stored events', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, {});
      await store.append(event);

      expect(await store.exists(event.metadata.id)).toBe(true);
    });

    it('returns false for unknown events', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, {});
      expect(await store.exists(event.metadata.id)).toBe(false);
    });
  });

  describe('concurrent appends', () => {
    it('produce complete sequential records', async () => {
      store = await createStore();
      const events = Array.from({ length: 10 }, (_, i) =>
        factory.createEvent(`concurrent.${i}` as EventType, { index: i }),
      );

      await Promise.all(events.map((e) => store.append(e)));

      const all = await store.loadAll();
      expect(all).toHaveLength(10);

      const indexes = all.map((e) => (e.payload as Record<string, number>).index).sort();
      expect(indexes).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9]);
    });
  });

  describe('corruption detection', () => {
    it('rejects sequence gaps', async () => {
      const filePath = join(tmpDir, 'gaps.jsonl');
      const adapter = new NodeFileSystemAdapter();
      await adapter.ensureDirectory(tmpDir);
      await adapter.createFile(filePath);
      await adapter.appendFile(filePath, '{"sequence":1,"event":{"metadata":{"id":"a","type":"t","version":1,"timestamp":"2026-01-01T00:00:00.000Z","source":"s","correlationId":null,"causationId":null},"payload":{}}}\n');
      await adapter.appendFile(filePath, '{"sequence":3,"event":{"metadata":{"id":"b","type":"t","version":1,"timestamp":"2026-01-01T00:00:00.000Z","source":"s","correlationId":null,"causationId":null},"payload":{}}}\n');

      const s = new FileEventStore({
        filePath,
        fileSystem: adapter,
        serializer: new JsonEventSerializer(),
        deserializer: new JsonEventDeserializer(),
      });

      await expect(s.initialize()).rejects.toThrow(CorruptedEventStoreError);
    });

    it('rejects duplicate sequences', async () => {
      const filePath = join(tmpDir, 'dup-seq.jsonl');
      const adapter = new NodeFileSystemAdapter();
      await adapter.ensureDirectory(tmpDir);
      await adapter.createFile(filePath);
      await adapter.appendFile(filePath, '{"sequence":1,"event":{"metadata":{"id":"a","type":"t","version":1,"timestamp":"2026-01-01T00:00:00.000Z","source":"s","correlationId":null,"causationId":null},"payload":{}}}\n');
      await adapter.appendFile(filePath, '{"sequence":1,"event":{"metadata":{"id":"b","type":"t","version":1,"timestamp":"2026-01-01T00:00:00.000Z","source":"s","correlationId":null,"causationId":null},"payload":{}}}\n');

      const s = new FileEventStore({
        filePath,
        fileSystem: adapter,
        serializer: new JsonEventSerializer(),
        deserializer: new JsonEventDeserializer(),
      });

      await expect(s.initialize()).rejects.toThrow(CorruptedEventStoreError);
    });

    it('rejects duplicate event IDs in existing storage', async () => {
      const filePath = join(tmpDir, 'dup-id.jsonl');
      const adapter = new NodeFileSystemAdapter();
      await adapter.ensureDirectory(tmpDir);
      await adapter.createFile(filePath);
      await adapter.appendFile(filePath, '{"sequence":1,"event":{"metadata":{"id":"same-id","type":"t","version":1,"timestamp":"2026-01-01T00:00:00.000Z","source":"s","correlationId":null,"causationId":null},"payload":{}}}\n');
      await adapter.appendFile(filePath, '{"sequence":2,"event":{"metadata":{"id":"same-id","type":"t","version":1,"timestamp":"2026-01-01T00:00:00.000Z","source":"s","correlationId":null,"causationId":null},"payload":{}}}\n');

      const s = new FileEventStore({
        filePath,
        fileSystem: adapter,
        serializer: new JsonEventSerializer(),
        deserializer: new JsonEventDeserializer(),
      });

      await expect(s.initialize()).rejects.toThrow(CorruptedEventStoreError);
    });

    it('rejects malformed records', async () => {
      const filePath = join(tmpDir, 'malformed.jsonl');
      const adapter = new NodeFileSystemAdapter();
      await adapter.ensureDirectory(tmpDir);
      await adapter.createFile(filePath);
      await adapter.appendFile(filePath, 'not-json\n');

      const s = new FileEventStore({
        filePath,
        fileSystem: adapter,
        serializer: new JsonEventSerializer(),
        deserializer: new JsonEventDeserializer(),
      });

      await expect(s.initialize()).rejects.toThrow(CorruptedEventStoreError);
    });
  });

  describe('load', () => {
    it('returns null for unknown event ID', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, {});
      const loaded = await store.load(event.metadata.id);
      expect(loaded).toBeNull();
    });

    it('loads by event ID', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, { value: 42 });
      await store.append(event);

      const loaded = await store.load(event.metadata.id);
      expect(loaded?.metadata.id).toBe(event.metadata.id);
      expect(loaded?.payload).toEqual({ value: 42 });
    });
  });

  describe('serialization errors', () => {
    it('rejects NaN in payload', async () => {
      store = await createStore();
      const event = factory.createEvent('test.event' as EventType, { value: NaN });
      await expect(store.append(event)).rejects.toThrow('Serialization failed');
    });

    it('rejects circular payload', async () => {
      store = await createStore();
      const payload: Record<string, unknown> = { name: 'loop' };
      payload.self = payload;
      const event = factory.createEvent('test.event' as EventType, payload);
      await expect(store.append(event)).rejects.toThrow('Serialization failed');
    });
  });
});
