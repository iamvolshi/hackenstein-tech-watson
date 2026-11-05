export function deepFreeze<T>(value: T): Readonly<T> {
  if (value === null || typeof value !== 'object') {
    return value;
  }

  if (Array.isArray(value)) {
    for (const item of value) {
      deepFreeze(item);
    }
  } else {
    for (const key of Object.keys(value)) {
      const val = (value as Record<string, unknown>)[key];
      if (val !== null && typeof val === 'object') {
        deepFreeze(val);
      }
    }
  }

  return Object.freeze(value);
}
