import type { EventEnvelope } from '@archetron/watson-events';
import type { EventDispatchContext } from './event-dispatch-context.js';

export interface EventSubscriber {
  handle(event: EventEnvelope<unknown>, context: EventDispatchContext): Promise<void>;
}
