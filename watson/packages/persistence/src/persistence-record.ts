import type { EventEnvelope } from '@archetron/watson-events';

export interface PersistenceRecord<TPayload = unknown> {
  readonly sequence: number;
  readonly event: EventEnvelope<TPayload>;
}
