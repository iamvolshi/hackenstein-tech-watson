import type { EventEnvelope } from './event-envelope.js';

export interface EventPublisher {
  publish<TPayload>(event: EventEnvelope<TPayload>): Promise<void>;
}
