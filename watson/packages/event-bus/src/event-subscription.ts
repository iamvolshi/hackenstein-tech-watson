import type { EventSubscriber } from './event-subscriber.js';
import type { EventFilter } from './event-filter.js';

export interface EventSubscription {
  readonly subscriber: EventSubscriber;
  readonly filter: EventFilter;
  readonly priority: number;
  readonly registrationOrder: number;
}
