import type { EvidenceProvider } from './evidence-provider.js';

export interface ProviderFactoryConfig {
  readonly providers: Record<string, Record<string, unknown>>;
}

export class EvidenceProviderFactory {
  private readonly _factories: Map<string, (config: Record<string, unknown>) => EvidenceProvider> = new Map();

  registerFactory(type: string, factory: (config: Record<string, unknown>) => EvidenceProvider): void {
    if (this._factories.has(type)) {
      throw new Error(`Factory already registered for type: ${type}`);
    }
    this._factories.set(type, factory);
  }

  create(type: string, config: Record<string, unknown>): EvidenceProvider {
    const factory = this._factories.get(type);
    if (!factory) {
      throw new Error(`No factory registered for provider type: ${type}`);
    }
    return factory(config);
  }

  hasFactory(type: string): boolean {
    return this._factories.has(type);
  }

  registeredTypes(): readonly string[] {
    return [...this._factories.keys()];
  }
}
