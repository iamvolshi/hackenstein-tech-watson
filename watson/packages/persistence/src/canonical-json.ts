import { EventSerializationError } from './errors.js';

export function canonicalStringify(value: unknown): string {
  const seen = new Set<object>();

  function validate(v: unknown, path: string): void {
    if (v === null || typeof v === 'boolean' || typeof v === 'string') {
      return;
    }
    if (typeof v === 'number') {
      if (!Number.isFinite(v)) {
        throw new EventSerializationError(`Unsupported number at ${path}: ${v}`);
      }
      return;
    }
    if (Array.isArray(v)) {
      if (seen.has(v)) {
        throw new EventSerializationError(`Circular reference at ${path}`);
      }
      seen.add(v);
      for (let i = 0; i < v.length; i++) {
        validate(v[i], `${path}[${i}]`);
      }
      return;
    }
    if (typeof v === 'object') {
      if (seen.has(v)) {
        throw new EventSerializationError(`Circular reference at ${path}`);
      }
      const proto = Object.getPrototypeOf(v);
      if (proto !== Object.prototype && proto !== null) {
        const ctor = (v as { constructor?: { name?: string } }).constructor;
        throw new EventSerializationError(
          `Unsupported value at ${path}: class instance (${ctor?.name ?? 'unknown'})`,
        );
      }
      seen.add(v);
      const keys = Object.keys(v as Record<string, unknown>);
      for (const key of keys) {
        validate((v as Record<string, unknown>)[key], `${path}.${key}`);
      }
      return;
    }
    throw new EventSerializationError(`Unsupported value at ${path}: ${typeof v}`);
  }

  validate(value, '<root>');

  return jsonStringifySorted(value);
}

function jsonStringifySorted(value: unknown): string {
  if (value === null) return 'null';
  if (typeof value === 'boolean' || typeof value === 'number') return JSON.stringify(value);
  if (typeof value === 'string') return JSON.stringify(value);

  if (Array.isArray(value)) {
    const items = value.map(jsonStringifySorted);
    return `[${items.join(',')}]`;
  }

  if (typeof value === 'object') {
    const keys = Object.keys(value as Record<string, unknown>).sort();
    const pairs = keys.map(
      (k) => `${JSON.stringify(k)}:${jsonStringifySorted((value as Record<string, unknown>)[k])}`,
    );
    return `{${pairs.join(',')}}`;
  }

  throw new EventSerializationError(`Cannot stringify ${typeof value}`);
}

export { deepFreeze } from '@archetron/watson-foundation';
