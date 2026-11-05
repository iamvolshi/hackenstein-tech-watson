import type { ServiceToken } from './service-token.js';
import type { ServiceProvider } from './service-provider.js';
import type { ServiceScope } from './service-scope.js';

export interface ServiceDescriptor<T> {
  readonly token: ServiceToken<T>;
  readonly factory: (provider: ServiceProvider) => T;
  readonly scope: ServiceScope;
}
