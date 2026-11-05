export class EventBusError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'EventBusError';
  }
}

export class EventBusDisposedError extends EventBusError {
  constructor() {
    super('EventBus has been disposed');
  }
}

export class SubscriberExecutionError extends EventBusError {
  readonly eventType: string;
  override readonly cause: Error;

  constructor(eventType: string, cause: Error) {
    super(`Subscriber failed for event ${eventType}: ${cause.message}`);
    this.eventType = eventType;
    this.cause = cause;
  }
}

export class AggregateSubscriberError extends EventBusError {
  readonly eventType: string;
  readonly errors: readonly SubscriberExecutionError[];

  constructor(eventType: string, errors: SubscriberExecutionError[]) {
    super(
      `${errors.length} subscriber(s) failed for event ${eventType}: ${errors.map((e) => e.cause.message).join('; ')}`,
    );
    this.eventType = eventType;
    this.errors = errors;
  }
}

export class InvalidSubscriptionError extends EventBusError {}
