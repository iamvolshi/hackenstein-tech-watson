import {
  ConfigurationBuilder,
  InMemoryConfigurationProvider,
  ConfigurationSchema,
  DuplicateLayerError,
  InvalidConfigurationError,
} from '../src/index.js';

interface AppConfig {
  port: number;
  host: string;
}

function createAppSchema(): ConfigurationSchema<AppConfig> {
  return {
    validate: (values) => {
      const raw = values as Record<string, unknown>;
      return {
        port: Number(raw.port) || 3000,
        host: String(raw.host ?? 'localhost'),
      };
    },
  };
}

describe('ConfigurationBuilder', () => {
  it('builds configuration from a single layer', async () => {
    const builder = new ConfigurationBuilder();
    const config = await builder
      .addLayer('defaults', new InMemoryConfigurationProvider({ port: 8080, host: 'test' }))
      .setSchema(createAppSchema())
      .build<AppConfig>();

    expect(config.values.port).toBe(8080);
    expect(config.values.host).toBe('test');
  });

  it('layers override in order', async () => {
    const builder = new ConfigurationBuilder();
    const config = await builder
      .addLayer('defaults', new InMemoryConfigurationProvider({ port: 3000, host: 'default' }))
      .addLayer('overrides', new InMemoryConfigurationProvider({ port: 8080 }))
      .setSchema(createAppSchema())
      .build<AppConfig>();

    expect(config.values.port).toBe(8080);
    expect(config.values.host).toBe('default');
  });

  it('rejects duplicate layer IDs', () => {
    const builder = new ConfigurationBuilder();
    builder.addLayer('defaults', new InMemoryConfigurationProvider({}));

    expect(() =>
      builder.addLayer('defaults', new InMemoryConfigurationProvider({})),
    ).toThrow(DuplicateLayerError);
  });

  it('requires schema before build', async () => {
    const builder = new ConfigurationBuilder();
    builder.addLayer('defaults', new InMemoryConfigurationProvider({}));

    await expect(builder.build()).rejects.toThrow(InvalidConfigurationError);
  });

  it('is chainable', async () => {
    const builder = new ConfigurationBuilder();
    const config = await builder
      .addLayer('a', new InMemoryConfigurationProvider({ x: 1 }))
      .addLayer('b', new InMemoryConfigurationProvider({ y: 2 }))
      .setSchema(createAppSchema())
      .build<AppConfig>();

    expect(config.values.port).toBe(3000);
  });

  it('builds from three layers', async () => {
    const builder = new ConfigurationBuilder();
    const config = await builder
      .addLayer('defaults', new InMemoryConfigurationProvider({ port: 3000, host: 'default', debug: false }))
      .addLayer('env', new InMemoryConfigurationProvider({ port: 8080 }))
      .addLayer('overrides', new InMemoryConfigurationProvider({ host: 'prod' }))
      .setSchema(createAppSchema())
      .build<AppConfig>();

    expect(config.values.port).toBe(8080);
    expect(config.values.host).toBe('prod');
  });

  it('validates against schema during build', async () => {
    const schema: ConfigurationSchema<{ port: number }> = {
      validate: (_values) => {
        throw new Error('Invalid configuration');
      },
    };

    const builder = new ConfigurationBuilder();
    await expect(
      builder
        .addLayer('defaults', new InMemoryConfigurationProvider({}))
        .setSchema(schema)
        .build(),
    ).rejects.toThrow();
  });
});
