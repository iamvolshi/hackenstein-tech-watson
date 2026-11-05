import type { ServiceToken } from './service-token.js';
import { CircularDependencyError } from './errors.js';

export class ResolutionContext {
  private readonly _chain: ServiceToken<unknown>[] = [];

  enter<T>(token: ServiceToken<T>): void {
    if (this._chain.some((t) => t.id === token.id)) {
      const path = [...this._chain.map((t) => t.id), token.id].join(' → ');
      throw new CircularDependencyError(path);
    }
    this._chain.push(token);
  }

  exit(): void {
    this._chain.pop();
  }
}
