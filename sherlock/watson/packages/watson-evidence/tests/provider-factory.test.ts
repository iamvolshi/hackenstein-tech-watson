import { EvidenceProviderFactory } from '../src/provider-factory.js';
import { FilesystemStubProvider, GithubStubProvider } from '../src/providers/stub-providers.js';

describe('EvidenceProviderFactory', () => {
  it('registers a factory and creates a provider', () => {
    const factory = new EvidenceProviderFactory();
    factory.registerFactory('filesystem', () => new FilesystemStubProvider());
    const provider = factory.create('filesystem', {});
    expect(provider.providerId).toBe('filesystem');
  });

  it('throws when creating unregistered type', () => {
    const factory = new EvidenceProviderFactory();
    expect(() => factory.create('unknown', {})).toThrow('No factory registered');
  });

  it('throws when registering duplicate factory', () => {
    const factory = new EvidenceProviderFactory();
    factory.registerFactory('fs', () => new FilesystemStubProvider());
    expect(() => factory.registerFactory('fs', () => new FilesystemStubProvider())).toThrow('already registered');
  });

  it('lists registered factory types', () => {
    const factory = new EvidenceProviderFactory();
    factory.registerFactory('fs', () => new FilesystemStubProvider());
    factory.registerFactory('gh', () => new GithubStubProvider());
    expect(factory.registeredTypes()).toEqual(['fs', 'gh']);
  });

  it('checks factory existence', () => {
    const factory = new EvidenceProviderFactory();
    factory.registerFactory('fs', () => new FilesystemStubProvider());
    expect(factory.hasFactory('fs')).toBe(true);
    expect(factory.hasFactory('unknown')).toBe(false);
  });
});
