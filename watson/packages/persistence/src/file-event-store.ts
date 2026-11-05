import path from 'node:path';
import {
  EventId,
  EventEnvelope,
  EventStore,
  StoredEvent,
} from '@archetron/watson-events';
import type { EventSerializer } from './event-serializer.js';
import type { EventDeserializer } from './event-deserializer.js';
import type { FileSystemAdapter } from './file-system-adapter.js';
import type { PersistenceRecord } from './persistence-record.js';
import {
  DuplicateEventError,
  EventStoreInitializationError,
  EventStoreAppendError,
  CorruptedEventStoreError,
} from './errors.js';

export interface FileEventStoreOptions {
  readonly filePath: string;
  readonly fileSystem: FileSystemAdapter;
  readonly serializer: EventSerializer;
  readonly deserializer: EventDeserializer;
}

export class FileEventStore implements EventStore {
  private readonly _filePath: string;
  private readonly _fileSystem: FileSystemAdapter;
  private readonly _serializer: EventSerializer;
  private readonly _deserializer: EventDeserializer;
  private _initialized = false;
  private _records: PersistenceRecord[] = [];
  private _eventIds = new Set<EventId>();
  private _nextSequence = 1;
  private _appendQueue: Promise<void> = Promise.resolve();

  constructor(options: FileEventStoreOptions) {
    this._filePath = path.resolve(options.filePath);
    this._fileSystem = options.fileSystem;
    this._serializer = options.serializer;
    this._deserializer = options.deserializer;
  }

  async initialize(): Promise<void> {
    if (this._initialized) return;

    const dir = path.dirname(this._filePath);

    try {
      await this._fileSystem.ensureDirectory(dir);
    } catch (err) {
      throw new EventStoreInitializationError(
        `Failed to create directory '${dir}': ${(err as Error).message}`,
        this._filePath,
      );
    }

    const exists = await this._fileSystem.fileExists(this._filePath);

    if (!exists) {
      try {
        await this._fileSystem.createFile(this._filePath);
      } catch (err) {
        throw new EventStoreInitializationError(
          `Failed to create file '${this._filePath}': ${(err as Error).message}`,
          this._filePath,
        );
      }
    }

    await this._loadExisting();

    this._initialized = true;
  }

  async append<TPayload>(event: EventEnvelope<TPayload>): Promise<void> {
    this._ensureInitialized();

    return new Promise<void>((resolve, reject) => {
      this._appendQueue = this._appendQueue.then(async () => {
        try {
          await this._appendInternal(event);
          resolve();
        } catch (err) {
          reject(err);
        }
      });
    });
  }

  async load<TPayload>(eventId: EventId): Promise<EventEnvelope<TPayload> | null> {
    this._ensureInitialized();
    const record = this._records.find((r) => r.event.metadata.id === eventId);
    return (record?.event as EventEnvelope<TPayload>) ?? null;
  }

  async loadAllRecords<TPayload>(): Promise<readonly StoredEvent<TPayload>[]> {
    this._ensureInitialized();
    return this._records.map((r) => ({ sequence: r.sequence, event: r.event as EventEnvelope<TPayload> }));
  }

  async loadAll<TPayload>(): Promise<readonly EventEnvelope<TPayload>[]> {
    this._ensureInitialized();
    return this._records.map((r) => r.event as EventEnvelope<TPayload>);
  }

  async exists(eventId: EventId): Promise<boolean> {
    this._ensureInitialized();
    return this._eventIds.has(eventId);
  }

  private async _appendInternal<TPayload>(event: EventEnvelope<TPayload>): Promise<void> {
    if (this._eventIds.has(event.metadata.id)) {
      throw new DuplicateEventError(event.metadata.id);
    }

    const record: PersistenceRecord<TPayload> = {
      sequence: this._nextSequence,
      event,
    };

    let line: string;
    try {
      line = this._serializer.serialize(record);
    } catch (err) {
      throw new EventStoreAppendError(
        `Serialization failed: ${(err as Error).message}`,
        this._filePath,
      );
    }

    try {
      await this._fileSystem.appendFile(this._filePath, line + '\n');
    } catch (err) {
      throw new EventStoreAppendError(
        `Failed to append to '${this._filePath}': ${(err as Error).message}`,
        this._filePath,
      );
    }

    this._records.push(record);
    this._eventIds.add(event.metadata.id);
    this._nextSequence++;
  }

  private async _loadExisting(): Promise<void> {
    const content = await this._fileSystem.readFile(this._filePath);
    if (content.length === 0) return;

    const lines = content.split('\n');
    const loaded: PersistenceRecord[] = [];
    const seenEventIds = new Set<EventId>();
    const seenSequences = new Set<number>();

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (line === undefined) continue;
      if (i === lines.length - 1 && line.length === 0) continue;

      let record: PersistenceRecord;
      try {
        record = this._deserializer.deserialize(line);
      } catch (err) {
        throw new CorruptedEventStoreError(
          `Failed to deserialize line ${i + 1}: ${(err as Error).message}`,
          this._filePath,
        );
      }

      if (seenSequences.has(record.sequence)) {
        throw new CorruptedEventStoreError(
          `Duplicate sequence number ${record.sequence} at line ${i + 1}`,
          this._filePath,
        );
      }

      if (seenEventIds.has(record.event.metadata.id)) {
        throw new CorruptedEventStoreError(
          `Duplicate event ID at line ${i + 1}`,
          this._filePath,
        );
      }

      if (loaded.length > 0) {
        const prev = loaded[loaded.length - 1] as PersistenceRecord;
        if (record.sequence !== prev.sequence + 1) {
          throw new CorruptedEventStoreError(
            `Sequence gap: expected ${prev.sequence + 1}, got ${record.sequence} at line ${i + 1}`,
            this._filePath,
          );
        }
      } else if (record.sequence !== 1) {
        throw new CorruptedEventStoreError(
          `First record must have sequence 1, got ${record.sequence}`,
          this._filePath,
        );
      }

      seenSequences.add(record.sequence);
      seenEventIds.add(record.event.metadata.id);
      loaded.push(record);
    }

    this._records = loaded;
    this._eventIds = seenEventIds;
    this._nextSequence = loaded.length > 0
      ? (loaded[loaded.length - 1] as PersistenceRecord).sequence + 1
      : 1;
  }

  private _ensureInitialized(): void {
    if (!this._initialized) {
      throw new EventStoreInitializationError(
        'Event store has not been initialized. Call initialize() first.',
        this._filePath,
      );
    }
  }
}
