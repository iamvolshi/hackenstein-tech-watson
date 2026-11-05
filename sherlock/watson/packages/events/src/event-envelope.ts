import type { EventMetadata } from './event-metadata.js';

export interface EventEnvelope<TPayload = unknown> {
  readonly metadata: EventMetadata;
  readonly payload: TPayload;
}
