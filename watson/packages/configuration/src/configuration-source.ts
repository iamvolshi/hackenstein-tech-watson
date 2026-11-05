import type { ConfigurationProvider } from './configuration-provider.js';

export interface ConfigurationSource {
  readonly id: string;
  readonly provider: ConfigurationProvider;
}
