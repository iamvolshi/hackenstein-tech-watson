import { mergeDeep } from '../src/index.js';

describe('mergeDeep', () => {
  it('primitives are overridden', () => {
    const result = mergeDeep(
      { timeout: 30, host: 'default' },
      { timeout: 60 },
    );
    expect(result).toEqual({ timeout: 60, host: 'default' });
  });

  it('objects are merged recursively', () => {
    const result = mergeDeep(
      { server: { port: 3000, host: 'localhost' } },
      { server: { port: 8080 } },
    );
    expect(result).toEqual({
      server: { port: 8080, host: 'localhost' },
    });
  });

  it('arrays are replaced, not merged', () => {
    const result = mergeDeep(
      { providers: ['gemini', 'openai'] },
      { providers: ['anthropic'] },
    );
    expect(result).toEqual({ providers: ['anthropic'] });
  });

  it('undefined values are ignored', () => {
    const result = mergeDeep(
      { timeout: 30, host: 'local' },
      { timeout: undefined, port: 8080 },
    );
    expect(result).toEqual({ timeout: 30, host: 'local', port: 8080 });
  });

  it('null is a valid override value', () => {
    const result = mergeDeep(
      { timeout: 30, host: 'local' },
      { host: null },
    );
    expect(result).toEqual({ timeout: 30, host: null });
  });

  it('deeply nested objects merge recursively', () => {
    const result = mergeDeep(
      { a: { b: { c: 1, d: 2 }, e: 3 } },
      { a: { b: { c: 10 } } },
    );
    expect(result).toEqual({ a: { b: { c: 10, d: 2 }, e: 3 } });
  });

  it('does not mutate base object', () => {
    const base = { timeout: 30, server: { port: 3000 } };
    const override = { timeout: 60 };

    mergeDeep(base, override);
    expect(base).toEqual({ timeout: 30, server: { port: 3000 } });
  });

  it('handles empty overrides', () => {
    const result = mergeDeep({ a: 1, b: 2 }, {});
    expect(result).toEqual({ a: 1, b: 2 });
  });

  it('handles empty base', () => {
    const result = mergeDeep({}, { a: 1, b: 2 });
    expect(result).toEqual({ a: 1, b: 2 });
  });
});
