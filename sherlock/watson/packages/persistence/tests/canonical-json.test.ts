import { canonicalStringify, deepFreeze } from '../src/index.js';

describe('canonicalStringify', () => {
  it('serializes null', () => {
    expect(canonicalStringify(null)).toBe('null');
  });

  it('serializes boolean', () => {
    expect(canonicalStringify(true)).toBe('true');
    expect(canonicalStringify(false)).toBe('false');
  });

  it('serializes numbers', () => {
    expect(canonicalStringify(42)).toBe('42');
    expect(canonicalStringify(-1.5)).toBe('-1.5');
    expect(canonicalStringify(0)).toBe('0');
  });

  it('serializes strings', () => {
    expect(canonicalStringify('hello')).toBe('"hello"');
  });

  it('serializes arrays preserving order', () => {
    expect(canonicalStringify([1, 2, 3])).toBe('[1,2,3]');
  });

  it('serializes nested arrays', () => {
    expect(canonicalStringify([1, [2, 3]])).toBe('[1,[2,3]]');
  });

  it('sorts object keys alphabetically', () => {
    const result = canonicalStringify({ z: 1, a: 2, m: 3 });
    expect(result).toBe('{"a":2,"m":3,"z":1}');
  });

  it('sorts nested object keys recursively', () => {
    const result = canonicalStringify({ b: { y: 1, x: 2 }, a: 3 });
    expect(result).toBe('{"a":3,"b":{"x":2,"y":1}}');
  });

  it('produces identical output for logically identical objects', () => {
    const obj1 = { b: 1, a: 2 };
    const obj2 = { a: 2, b: 1 };
    expect(canonicalStringify(obj1)).toBe(canonicalStringify(obj2));
  });

  it('rejects undefined', () => {
    expect(() => canonicalStringify(undefined)).toThrow();
  });

  it('rejects NaN', () => {
    expect(() => canonicalStringify({ value: NaN })).toThrow();
  });

  it('rejects Infinity', () => {
    expect(() => canonicalStringify({ value: Infinity })).toThrow();
  });

  it('rejects -Infinity', () => {
    expect(() => canonicalStringify({ value: -Infinity })).toThrow();
  });

  it('rejects circular references', () => {
    const obj: Record<string, unknown> = { a: 1 };
    obj.self = obj;
    expect(() => canonicalStringify(obj)).toThrow();
  });

  it('rejects Date objects', () => {
    expect(() => canonicalStringify({ date: new Date() })).toThrow();
  });

  it('rejects Map objects', () => {
    expect(() => canonicalStringify({ map: new Map() })).toThrow();
  });

  it('rejects Set objects', () => {
    expect(() => canonicalStringify({ set: new Set() }) ).toThrow();
  });

  it('rejects functions', () => {
    expect(() => canonicalStringify({ fn: () => 1 })).toThrow();
  });

  it('output contains no newlines', () => {
    const result = canonicalStringify({ a: { b: [1, 2, 3] } });
    expect(result).not.toContain('\n');
  });

  it('does not mutate input', () => {
    const input = { z: 1, a: 2 };
    canonicalStringify(input);
    expect(Object.keys(input)).toEqual(['z', 'a']);
  });
});

describe('deepFreeze', () => {
  it('freezes plain objects', () => {
    const obj = deepFreeze({ a: 1, b: 2 });
    expect(Object.isFrozen(obj)).toBe(true);
  });

  it('freezes nested objects recursively', () => {
    const obj = deepFreeze({ a: { b: { c: 3 } } });
    expect(Object.isFrozen(obj)).toBe(true);
    expect(Object.isFrozen(obj.a)).toBe(true);
    expect(Object.isFrozen((obj.a as Record<string, unknown>).b)).toBe(true);
  });

  it('freezes arrays', () => {
    const arr = deepFreeze([1, [2, 3]]);
    expect(Object.isFrozen(arr)).toBe(true);
    expect(Object.isFrozen(arr[1])).toBe(true);
  });

  it('returns primitives as-is', () => {
    expect(deepFreeze(42)).toBe(42);
    expect(deepFreeze('hello')).toBe('hello');
    expect(deepFreeze(null)).toBeNull();
    expect(deepFreeze(true)).toBe(true);
  });
});
