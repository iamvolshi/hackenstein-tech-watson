import type { ServiceToken } from './service-token.js';

export interface ServiceProvider {
  resolve<T>(token: ServiceToken<T>): T;
}
