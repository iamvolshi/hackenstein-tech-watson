import {
  InMemoryConfigurationProvider,
  EnvironmentConfigurationProvider,
} from '../src/index.js';

describe('InMemoryConfigurationProvider', () => {
  it('returns supplied values', async () => {
    const provider = new InMemoryConfigurationProvider({
      port: 8080,
      host: 'localhost',
    });

    const values = await provider.load();
    expect(values).toEqual({ port: 8080, host: 'localhost' });
  });

  it('returns a copy, not the original', async () => {
    const original: Record<string, unknown> = { key: 'value' };
    const provider = new InMemoryConfigurationProvider(original);

    const values = await provider.load();
    values.key = 'modified';

    const values2 = await provider.load();
    expect(values2).toEqual({ key: 'value' });
  });

  it('returns empty object for no values', async () => {
    const provider = new InMemoryConfigurationProvider({});
    const values = await provider.load();
    expect(values).toEqual({});
  });
});

describe('EnvironmentConfigurationProvider', () => {
  const OLD_ENV = process.env;

  beforeEach(() => {
    process.env = { ...OLD_ENV };
    process.env.TEST__PORT = '8080';
    process.env.TEST__HOST = 'localhost';
    process.env.UNRELATED_VAR = 'should-be-ignored';
  });

  afterEach(() => {
    process.env = OLD_ENV;
  });

  it('loads variables with matching prefix', async () => {
    const provider = new EnvironmentConfigurationProvider('TEST__');
    const values = await provider.load();

    expect(values).toEqual({
      PORT: '8080',
      HOST: 'localhost',
    });
  });

  it('ignores unrelated environment variables', async () => {
    const provider = new EnvironmentConfigurationProvider('NONEXISTENT__');
    const values = await provider.load();

    expect(values).toEqual({});
  });

  it('returns strings only, no automatic parsing', async () => {
    process.env.TEST__COUNT = '42';
    process.env.TEST__FLAG = 'true';

    const provider = new EnvironmentConfigurationProvider('TEST__');
    const values = await provider.load();

    expect(values.COUNT).toBe('42');
    expect(typeof values.COUNT).toBe('string');
    expect(values.FLAG).toBe('true');
    expect(typeof values.FLAG).toBe('string');
  });
});
