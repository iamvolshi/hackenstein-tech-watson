import type { EventEnvelope } from '@archetron/watson-events';
import type { EventBus } from './event-bus.js';
import type { EventSubscriber } from './event-subscriber.js';
import type { EventFilter } from './event-filter.js';
import type { SubscriptionHandle } from './subscription-handle.js';
import type { EventDispatchContext } from './event-dispatch-context.js';
import type { EventSubscription } from './event-subscription.js';
import { SubscriberRegistry } from './subscriber-registry.js';
import {
  EventBusDisposedError,
  SubscriberExecutionError,
  AggregateSubscriberError,
} from './event-bus-errors.js';
import type { Logger } from '@archetron/watson-logging';
import type { ServiceProvider } from '@archetron/watson-container';

export interface EventBusClock {
  now(): number;
}

export interface EventBusIdGenerator {
  generate(): string;
}

export interface InMemoryEventBusOptions {
  readonly clock: EventBusClock;
  readonly idGenerator: EventBusIdGenerator;
  readonly logger: Logger;
  readonly serviceProvider: ServiceProvider;
}

export class InMemoryEventBus implements EventBus {
  private readonly _registry: SubscriberRegistry;
  private readonly _clock: EventBusClock;
  private readonly _idGenerator: EventBusIdGenerator;
  private readonly _logger: Logger;
  private readonly _serviceProvider: ServiceProvider;
  private _disposed = false;

  constructor(options: InMemoryEventBusOptions) {
    this._registry = new SubscriberRegistry();
    this._clock = options.clock;
    this._idGenerator = options.idGenerator;
    this._logger = options.logger;
    this._serviceProvider = options.serviceProvider;
  }

  async publish(envelope: EventEnvelope<unknown>): Promise<void> {
    this.ensureNotDisposed();

    const subscribers = this._registry.findSubscribers(envelope);

    if (subscribers.length === 0) {
      this._logger.debug(`No subscribers for event ${envelope.metadata.type}`);
      return;
    }

    const context: EventDispatchContext = {
      logger: this._logger,
      serviceProvider: this._serviceProvider,
      publishTime: this._clock.now(),
      dispatchId: this._idGenerator.generate(),
    };

    const errors: SubscriberExecutionError[] = [];

    for (const sub of subscribers) {
      try {
        await sub.subscriber.handle(envelope, context);
      } catch (err: unknown) {
        const error = err instanceof Error ? err : new Error(String(err));
        this._logger.error(
          `Subscriber failed for event ${envelope.metadata.type}: ${error.message}`,
        );
        errors.push(new SubscriberExecutionError(envelope.metadata.type, error));
      }
    }

    if (errors.length > 0) {
      throw new AggregateSubscriberError(envelope.metadata.type, errors);
    }
  }

  subscribe(
    subscriber: EventSubscriber,
    filter?: EventFilter,
    priority?: number,
  ): SubscriptionHandle {
    this.ensureNotDisposed();

    const subscription: EventSubscription = this._registry.register(
      subscriber,
      filter,
      priority,
    );

    this._logger.debug(
      `Subscribed to events (priority=${subscription.priority})`,
    );

    return {
      unsubscribe: () => {
        this._registry.unregister(subscription);
        this._logger.debug('Unsubscribed from events');
      },
      isActive: () => {
        return this._registry.isRegistered(subscription);
      },
    };
  }

  dispose(): void {
    this._disposed = true;
    this._registry.clear();
    this._logger.info('EventBus disposed');
  }

  private ensureNotDisposed(): void {
    if (this._disposed) {
      throw new EventBusDisposedError();
    }
  }
}
