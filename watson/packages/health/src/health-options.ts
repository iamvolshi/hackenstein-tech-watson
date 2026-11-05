import { InvalidHealthOptionsError } from './health-errors.js';

export interface HealthOptions {
  readonly defaultTimeoutMs: number;
  readonly unknownIsUnhealthy: boolean;
}

export function validateOptions(options: HealthOptions): HealthOptions {
  if (!Number.isFinite(options.defaultTimeoutMs) || options.defaultTimeoutMs <= 0) {
    throw new InvalidHealthOptionsError(
      'defaultTimeoutMs must be finite and greater than zero',
    );
  }
  return options;
}

export const DEFAULT_HEALTH_OPTIONS: HealthOptions = {
  defaultTimeoutMs: 5000,
  unknownIsUnhealthy: true,
};
