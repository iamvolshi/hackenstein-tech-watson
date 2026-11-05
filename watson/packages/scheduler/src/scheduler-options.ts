import type { Clock } from './clock.js';
import type { Logger } from '@archetron/watson-logging';

export interface SchedulerOptions {
  readonly clock: Clock;
  readonly logger: Logger;
}
