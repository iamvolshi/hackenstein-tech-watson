import type { EventEnvelope } from '@archetron/watson-events';
import type { EventSubscriber } from './event-subscriber.js';
import type { EventFilter } from './event-filter.js';
import type { EventSubscription } from './event-subscription.js';
import { AllEventsFilter } from './event-filter.js';

export class SubscriberRegistry {
  private readonly _subscriptions: EventSubscription[] = [];
  private _nextOrder = 0;

  register(
    subscriber: EventSubscriber,
    filter?: EventFilter,
    priority?: number,
  ): EventSubscription {
    const subscription: EventSubscription = {
      subscriber,
      filter: filter ?? new AllEventsFilter(),
      priority: priority ?? 0,
      registrationOrder: this._nextOrder++,
    };
    this._subscriptions.push(subscription);
    return subscription;
  }

  unregister(subscription: EventSubscription): void {
    const idx = this._subscriptions.indexOf(subscription);
    if (idx >= 0) {
      this._subscriptions.splice(idx, 1);
    }
  }

  findSubscribers(envelope: EventEnvelope<unknown>): EventSubscription[] {
    return this._subscriptions
      .filter((s) => s.filter.matches(envelope))
      .sort((a, b) => {
        if (a.priority !== b.priority) {
          return b.priority - a.priority;
        }
        return a.registrationOrder - b.registrationOrder;
      });
  }

  isRegistered(subscription: EventSubscription): boolean {
    return this._subscriptions.indexOf(subscription) >= 0;
  }

  get count(): number {
    return this._subscriptions.length;
  }

  clear(): void {
    this._subscriptions.length = 0;
  }
}
