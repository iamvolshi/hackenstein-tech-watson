import type { EventId } from '@archetron/watson-events';

export interface ReplayProgress {
  readonly processedEvents: number;
  readonly totalEvents: number;
  readonly currentSequence: number;
  readonly currentEventId: EventId | null;
}
