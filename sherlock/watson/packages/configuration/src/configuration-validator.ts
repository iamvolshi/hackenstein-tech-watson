import { ConfigurationValidationError } from './configuration-errors.js';

export const ConfigurationValidator = {
  required(value: unknown, key: string): void {
    if (value === undefined || value === null) {
      throw new ConfigurationValidationError(key, 'is required');
    }
  },

  string(value: unknown, key: string): string {
    if (typeof value !== 'string') {
      throw new ConfigurationValidationError(
        key,
        `expected string, got ${typeof value}`,
      );
    }
    return value;
  },

  number(
    value: unknown,
    key: string,
    range?: { min?: number; max?: number },
  ): number {
    const num = Number(value);
    if (isNaN(num)) {
      throw new ConfigurationValidationError(
        key,
        `expected number, got ${typeof value}`,
      );
    }
    if (range?.min !== undefined && num < range.min) {
      throw new ConfigurationValidationError(
        key,
        `must be >= ${range.min}, got ${num}`,
      );
    }
    if (range?.max !== undefined && num > range.max) {
      throw new ConfigurationValidationError(
        key,
        `must be <= ${range.max}, got ${num}`,
      );
    }
    return num;
  },

  boolean(value: unknown, key: string): boolean {
    if (typeof value !== 'boolean') {
      throw new ConfigurationValidationError(
        key,
        `expected boolean, got ${typeof value}`,
      );
    }
    return value;
  },

  enum<T extends string>(
    value: unknown,
    key: string,
    options: readonly T[],
  ): T {
    if (!options.includes(value as T)) {
      throw new ConfigurationValidationError(
        key,
        `must be one of: ${options.join(', ')}, got ${String(value)}`,
      );
    }
    return value as T;
  },

  custom(
    value: unknown,
    key: string,
    predicate: (v: unknown) => boolean,
    message?: string,
  ): void {
    if (!predicate(value)) {
      throw new ConfigurationValidationError(
        key,
        message ?? 'failed custom validation',
      );
    }
  },
};
