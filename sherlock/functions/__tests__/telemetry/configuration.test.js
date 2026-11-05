const config = require('../../telemetry/configuration');

describe('Telemetry Configuration', () => {
  beforeEach(() => {
    config.reset();
  });

  afterEach(() => {
    delete process.env.RATTER_TELEMETRY_ENABLED;
    delete process.env.RATTER_BASE_URL;
    delete process.env.RATTER_RUNTIME_ID;
  });

  test('load returns defaults when no env vars set', () => {
    delete process.env.RATTER_TELEMETRY_ENABLED;
    config.reset();
    const cfg = config.load();
    expect(cfg.enabled).toBe(false);
    expect(cfg.baseUrl).toBe('http://localhost:3001');
    expect(cfg.runtimeId).toBe('sherlock-local');
    expect(cfg.maxAttempts).toBe(8);
  });

  test('load respects environment variables', () => {
    process.env.RATTER_TELEMETRY_ENABLED = 'true';
    process.env.RATTER_BASE_URL = 'http://ratter.example.com';
    process.env.RATTER_RUNTIME_ID = 'sherlock-prod';
    config.reset();
    const cfg = config.load();
    expect(cfg.enabled).toBe(true);
    expect(cfg.baseUrl).toBe('http://ratter.example.com');
    expect(cfg.runtimeId).toBe('sherlock-prod');
  });

  test('load caches config', () => {
    config.reset();
    const cfg1 = config.load();
    expect(cfg1.enabled).toBe(false);
    process.env.RATTER_TELEMETRY_ENABLED = 'true';
    const cfg2 = config.load();
    expect(cfg2.enabled).toBe(false);
  });

  test('reset clears cache', () => {
    config.reset();
    const cfg1 = config.load();
    expect(cfg1.enabled).toBe(false);
    process.env.RATTER_TELEMETRY_ENABLED = 'true';
    config.reset();
    const cfg2 = config.load();
    expect(cfg2.enabled).toBe(true);
  });

  test('generateDevKeyPair produces valid Ed25519 keys', () => {
    const keys = config.generateDevKeyPair();
    expect(keys.publicKey).toContain('BEGIN PUBLIC KEY');
    expect(keys.privateKey).toContain('BEGIN PRIVATE KEY');
  });
});
