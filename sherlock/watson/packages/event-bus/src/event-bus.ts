import type { EventEnvelope } from '@archetron/watson-events';
import type { EventSubscriber } from './event-subscriber.js';
import type { EventFilter } from './event-filter.js';
import type { SubscriptionHandle } from './subscription-handle.js';

export interface EventBus {
  publish(envelope: EventEnvelope<unknown>): Promise<void>;
  subscribe(
    subscriber: EventSubscriber,
    filter?: EventFilter,
    priority?: number,
  ): SubscriptionHandle;
  dispose(): void;
}
