import type { EventId, EventType } from '@archetron/watson-events';

export interface ReplayPosition {
  readonly sequence: number;
  readonly index: number;
  readonly eventId: EventId;
  readonly eventType: EventType;
}
