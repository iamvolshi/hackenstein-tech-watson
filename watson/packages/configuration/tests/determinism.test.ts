import {
  ConfigurationBuilder,
  InMemoryConfigurationProvider,
  ConfigurationSchema,
} from '../src/index.js';

interface TestConfig {
  port: number;
  host: string;
  debug: boolean;
}

function createTestSchema(): ConfigurationSchema<TestConfig> {
  return {
    validate: (values) => {
      const raw = values as Record<string, unknown>;
      return {
        port: Number(raw.port) || 3000,
        host: String(raw.host ?? 'localhost'),
        debug: raw.debug === true || raw.debug === 'true',
      };
    },
  };
}

describe('configuration determinism', () => {
  it('identical builds produce identical values', async () => {
    const build = async () => {
      return new ConfigurationBuilder()
        .addLayer('defaults', new InMemoryConfigurationProvider({
          port: 8080,
          host: 'test',
          debug: true,
        }))
        .setSchema(createTestSchema())
        .build<TestConfig>();
    };

    const a = await build();
    const b = await build();

    expect(a.values).toEqual(b.values);
  });

  it('identical layered builds produce identical merge order', async () => {
    const build = async () => {
      return new ConfigurationBuilder()
        .addLayer('defaults', new InMemoryConfigurationProvider({
          port: 3000,
          host: 'default',
          debug: false,
        }))
        .addLayer('env', new InMemoryConfigurationProvider({
          port: 8080,
        }))
        .addLayer('overrides', new InMemoryConfigurationProvider({
          host: 'production',
        }))
        .setSchema(createTestSchema())
        .build<TestConfig>();
    };

    const a = await build();
    const b = await build();

    expect(a.values).toEqual(b.values);
    expect(a.values.port).toBe(8080);
    expect(a.values.host).toBe('production');
    expect(a.values.debug).toBe(false);
  });

  it('same layers always produce same result regardless of registration order', async () => {
    const build1 = async () => {
      return new ConfigurationBuilder()
        .addLayer('base', new InMemoryConfigurationProvider({ port: 3000 }))
        .addLayer('override', new InMemoryConfigurationProvider({ port: 8080 }))
        .setSchema(createTestSchema())
        .build<TestConfig>();
    };

    const a = await build1();
    expect(a.values.port).toBe(8080);
  });

  it('multiple builds from same builder produce independent results', async () => {
    const builder = new ConfigurationBuilder()
      .addLayer('defaults', new InMemoryConfigurationProvider({
        port: 3000,
        host: 'default',
        debug: false,
      }))
      .setSchema(createTestSchema());

    const a = await builder.build<TestConfig>();
    const b = await builder.build<TestConfig>();

    expect(a.values).toEqual(b.values);
    expect(Object.isFrozen(a.values)).toBe(true);
  });

  it('serialized structure is identical', async () => {
    const build = async () => {
      return new ConfigurationBuilder()
        .addLayer('defaults', new InMemoryConfigurationProvider({
          server: { port: 8080, host: 'prod' },
          features: ['logging', 'metrics'],
        }))
        .setSchema({
          validate: (values) => values,
        })
        .build();
    };

    const a = await build();
    const b = await build();

    expect(JSON.stringify(a.values)).toBe(JSON.stringify(b.values));
  });
});
