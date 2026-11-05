import {
  deepFreeze,
  ConfigurationBuilder,
  InMemoryConfigurationProvider,
  ConfigurationSchema,
} from '../src/index.js';

describe('deepFreeze', () => {
  it('freezes top-level object', () => {
    const obj = { a: 1, b: 2 };
    const frozen = deepFreeze(obj);
    expect(Object.isFrozen(frozen)).toBe(true);
  });

  it('freezes nested objects', () => {
    const obj = { server: { port: 3000, host: 'local' } };
    const frozen = deepFreeze(obj);
    expect(Object.isFrozen(frozen)).toBe(true);
    expect(Object.isFrozen((frozen as Record<string, unknown>).server)).toBe(true);
  });

  it('freezes arrays', () => {
    const obj = { items: [1, 2, 3] };
    const frozen = deepFreeze(obj);
    expect(Object.isFrozen((frozen as Record<string, unknown>).items)).toBe(true);
  });

  it('prevents mutation of nested objects', () => {
    const obj = { nested: { value: 1 } };
    const frozen = deepFreeze(obj);

    expect(() => {
      (frozen as Record<string, Record<string, unknown>>).nested.value = 2;
    }).toThrow();
  });

  it('handles primitives', () => {
    expect(deepFreeze(42)).toBe(42);
    expect(deepFreeze('hello')).toBe('hello');
    expect(deepFreeze(true)).toBe(true);
    expect(deepFreeze(null)).toBe(null);
    expect(deepFreeze(undefined)).toBe(undefined);
  });

  it('prevents array mutation', () => {
    const arr = deepFreeze([1, 2, 3]);
    expect(() => (arr as number[]).push(4)).toThrow();
  });
});

describe('configuration immutability', () => {
  it('freezes built configuration', async () => {
    const schema: ConfigurationSchema<{ port: number; host: string }> = {
      validate: (values) => {
        const raw = values as Record<string, unknown>;
        return { port: Number(raw.port), host: String(raw.host) };
      },
    };

    const config = await new ConfigurationBuilder()
      .addLayer('defaults', new InMemoryConfigurationProvider({ port: 8080, host: 'test' }))
      .setSchema(schema)
      .build();

    expect(Object.isFrozen(config)).toBe(true);
    expect(Object.isFrozen(config.values)).toBe(true);
  });

  it('freezes nested objects in built configuration', async () => {
    const schema: ConfigurationSchema<{ server: { port: number; host: string } }> = {
      validate: (values) => {
        const raw = values as Record<string, unknown>;
        return {
          server: {
            port: Number((raw.server as Record<string, unknown>)?.port ?? 3000),
            host: String((raw.server as Record<string, unknown>)?.host ?? 'local'),
          },
        };
      },
    };

    const config = await new ConfigurationBuilder()
      .addLayer('defaults', new InMemoryConfigurationProvider({
        server: { port: 8080, host: 'prod' },
      }))
      .setSchema(schema)
      .build();

    expect(Object.isFrozen(config.values.server)).toBe(true);
  });
});
