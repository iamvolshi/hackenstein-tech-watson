import type { EvidenceProvider } from './evidence-provider.js';

export class EvidenceProviderRegistry {
  private readonly _providers = new Map<string, EvidenceProvider>();

  register(provider: EvidenceProvider): void {
    if (this._providers.has(provider.providerId)) {
      throw new Error(`Provider already registered: ${provider.providerId}`);
    }
    this._providers.set(provider.providerId, provider);
  }

  get(providerId: string): EvidenceProvider {
    const provider = this._providers.get(providerId);
    if (!provider) {
      throw new Error(`Provider not found: ${providerId}`);
    }
    return provider;
  }

  has(providerId: string): boolean {
    return this._providers.has(providerId);
  }

  list(): readonly EvidenceProvider[] {
    return [...this._providers.values()];
  }

  listIds(): readonly string[] {
    return [...this._providers.keys()];
  }

  remove(providerId: string): boolean {
    return this._providers.delete(providerId);
  }

  clear(): void {
    this._providers.clear();
  }

  get count(): number {
    return this._providers.size;
  }
}
