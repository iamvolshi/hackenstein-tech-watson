import type { EventId } from './event-id.js';
import type { EventType } from './event-type.js';

export interface EventMetadata {
  readonly id: EventId;
  readonly type: EventType;
  readonly version: number;
  readonly timestamp: number;
  readonly source: string;
  readonly correlationId: EventId | null;
  readonly causationId: EventId | null;
}
