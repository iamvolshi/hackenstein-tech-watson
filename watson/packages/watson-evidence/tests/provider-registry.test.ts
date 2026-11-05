import { EvidenceProviderRegistry } from '../src/provider-registry.js';
import { FilesystemStubProvider, GithubStubProvider, SlackStubProvider, EmailStubProvider, DatabaseStubProvider, WebhookStubProvider, RestStubProvider } from '../src/providers/stub-providers.js';

describe('EvidenceProviderRegistry', () => {
  it('registers and retrieves a provider', () => {
    const registry = new EvidenceProviderRegistry();
    const provider = new FilesystemStubProvider();
    registry.register(provider);
    expect(registry.get('filesystem')).toBe(provider);
    expect(registry.has('filesystem')).toBe(true);
  });

  it('throws when registering duplicate provider', () => {
    const registry = new EvidenceProviderRegistry();
    registry.register(new FilesystemStubProvider());
    expect(() => registry.register(new FilesystemStubProvider())).toThrow('already registered');
  });

  it('throws when retrieving unknown provider', () => {
    const registry = new EvidenceProviderRegistry();
    expect(() => registry.get('unknown')).toThrow('not found');
  });

  it('lists all registered providers', () => {
    const registry = new EvidenceProviderRegistry();
    registry.register(new FilesystemStubProvider());
    registry.register(new GithubStubProvider());
    expect(registry.list()).toHaveLength(2);
    expect(registry.listIds()).toEqual(['filesystem', 'github']);
  });

  it('removes a provider', () => {
    const registry = new EvidenceProviderRegistry();
    registry.register(new FilesystemStubProvider());
    expect(registry.remove('filesystem')).toBe(true);
    expect(registry.has('filesystem')).toBe(false);
  });

  it('clears all providers', () => {
    const registry = new EvidenceProviderRegistry();
    registry.register(new FilesystemStubProvider());
    registry.register(new GithubStubProvider());
    registry.clear();
    expect(registry.count).toBe(0);
  });
});

describe('Stub Providers', () => {
  it('all stubs have unique provider IDs', () => {
    const stubs = [
      new FilesystemStubProvider(),
      new GithubStubProvider(),
      new SlackStubProvider(),
      new EmailStubProvider(),
      new DatabaseStubProvider(),
      new WebhookStubProvider(),
      new RestStubProvider(),
    ];
    const ids = stubs.map((s) => s.providerId);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it('all stubs report unavailable status', async () => {
    const stubs = [new FilesystemStubProvider(), new GithubStubProvider(), new SlackStubProvider()];
    for (const stub of stubs) {
      const status = await stub.checkStatus();
      expect(status.providerId).toBe(stub.providerId);
      expect(status.status).toBe('unavailable');
      expect(status.message).toContain('Not implemented');
    }
  });

  it('all stubs throw NOT_IMPLEMENTED on collect', async () => {
    const stubs = [new FilesystemStubProvider(), new GithubStubProvider(), new SlackStubProvider()];
    for (const stub of stubs) {
      await expect(stub.collect({
        investigationId: 'inv_1',
        objective: 'test',
        scope: undefined,
        filters: undefined,
      })).rejects.toThrow('NOT_IMPLEMENTED');
    }
  });
});
