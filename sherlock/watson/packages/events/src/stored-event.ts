import type { EventEnvelope } from './event-envelope.js';

export interface StoredEvent<TPayload = unknown> {
  readonly sequence: number;
  readonly event: EventEnvelope<TPayload>;
}
