export class DuplicateEventError extends Error {
  readonly eventId: string;

  constructor(eventId: string) {
    super(`Duplicate event: '${eventId}'`);
    this.name = 'DuplicateEventError';
    this.eventId = eventId;
  }
}

export class InvalidPersistenceRecordError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'InvalidPersistenceRecordError';
  }
}

export class EventSerializationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'EventSerializationError';
  }
}

export class EventDeserializationError extends Error {
  readonly line: string;

  constructor(message: string, line: string) {
    super(message);
    this.name = 'EventDeserializationError';
    this.line = line;
  }
}

export class EventStoreInitializationError extends Error {
  readonly path: string;

  constructor(message: string, path: string) {
    super(message);
    this.name = 'EventStoreInitializationError';
    this.path = path;
  }
}

export class EventStoreReadError extends Error {
  readonly path: string;

  constructor(message: string, path: string) {
    super(message);
    this.name = 'EventStoreReadError';
    this.path = path;
  }
}

export class EventStoreAppendError extends Error {
  readonly path: string;

  constructor(message: string, path: string) {
    super(message);
    this.name = 'EventStoreAppendError';
    this.path = path;
  }
}

export class CorruptedEventStoreError extends Error {
  readonly path: string;

  constructor(message: string, path: string) {
    super(message);
    this.name = 'CorruptedEventStoreError';
    this.path = path;
  }
}
