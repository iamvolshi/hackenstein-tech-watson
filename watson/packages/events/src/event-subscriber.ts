import type { EventEnvelope } from './event-envelope.js';

export interface EventSubscriber {
  handle<TPayload>(event: EventEnvelope<TPayload>): Promise<void>;
}
