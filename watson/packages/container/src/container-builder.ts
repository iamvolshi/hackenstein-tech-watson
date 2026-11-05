import type { ServiceToken } from './service-token.js';
import type { ServiceProvider } from './service-provider.js';
import type { ServiceScope } from './service-scope.js';
import type { ServiceDescriptor } from './service-descriptor.js';
import type { Container } from './container.js';
import { ContainerImpl } from './container.js';
import {
  DuplicateServiceRegistrationError,
  InvalidServiceDescriptorError,
} from './errors.js';

export class ContainerBuilder {
  private readonly _descriptors = new Map<string, ServiceDescriptor<unknown>>();

  registerSingleton<T>(
    token: ServiceToken<T>,
    factory: (provider: ServiceProvider) => T,
  ): ContainerBuilder {
    this._register(token, factory, 'singleton');
    return this;
  }

  registerScoped<T>(
    token: ServiceToken<T>,
    factory: (provider: ServiceProvider) => T,
  ): ContainerBuilder {
    this._register(token, factory, 'scoped');
    return this;
  }

  registerTransient<T>(
    token: ServiceToken<T>,
    factory: (provider: ServiceProvider) => T,
  ): ContainerBuilder {
    this._register(token, factory, 'transient');
    return this;
  }

  build(): Container {
    return new ContainerImpl(this._descriptors);
  }

  private _register<T>(
    token: ServiceToken<T>,
    factory: (provider: ServiceProvider) => T,
    scope: ServiceScope,
  ): void {
    if (this._descriptors.has(token.id)) {
      throw new DuplicateServiceRegistrationError(token.id);
    }

    if (typeof factory !== 'function') {
      throw new InvalidServiceDescriptorError(
        token.id,
        'Factory must be a function',
      );
    }

    const desc: ServiceDescriptor<T> = { token, factory, scope };
    this._descriptors.set(token.id, desc as ServiceDescriptor<unknown>);
  }
}
