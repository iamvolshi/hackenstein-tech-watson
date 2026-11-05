import type { ServiceToken } from './service-token.js';
import type { ServiceProvider } from './service-provider.js';
import type { ServiceDescriptor } from './service-descriptor.js';
import type { Disposable } from './disposable.js';
import { ResolutionContext } from './resolution-context.js';
import {
  ServiceNotRegisteredError,
  ContainerDisposedError,
  InvalidServiceDescriptorError,
  AggregateDisposalError,
} from './errors.js';

export interface Container extends ServiceProvider {
  resolve<T>(token: ServiceToken<T>): T;
  createScope(): Container;
  dispose(): void;
}

export class ContainerImpl implements Container {
  private readonly _descriptors: ReadonlyMap<string, ServiceDescriptor<unknown>>;
  private readonly _singletonCache: Map<string, unknown>;
  private readonly _singletonDisposal: Disposable[];
  private readonly _scopedCache: Map<string, unknown>;
  private readonly _scopedDisposal: Disposable[];
  private _disposed = false;

  constructor(
    descriptors: ReadonlyMap<string, ServiceDescriptor<unknown>>,
    private readonly _parent?: ContainerImpl,
  ) {
    this._descriptors = descriptors;
    this._scopedCache = new Map();
    this._scopedDisposal = [];

    if (_parent) {
      this._singletonCache = _parent._singletonCache;
      this._singletonDisposal = _parent._singletonDisposal;
    } else {
      this._singletonCache = new Map();
      this._singletonDisposal = [];
    }
  }

  resolve<T>(token: ServiceToken<T>): T {
    this._ensureNotDisposed();

    const descriptor = this._descriptors.get(token.id);
    if (!descriptor) {
      throw new ServiceNotRegisteredError(token.id);
    }

    const context = new ResolutionContext();
    return this._resolveWithDescriptor(descriptor as ServiceDescriptor<T>, context);
  }

  createScope(): Container {
    this._ensureNotDisposed();
    return new ContainerImpl(this._descriptors, this);
  }

  dispose(): void {
    if (this._disposed) return;

    const errors: Error[] = [];

    for (let i = this._scopedDisposal.length - 1; i >= 0; i--) {
      const entry = this._scopedDisposal[i];
      if (entry) {
        try {
          entry.dispose();
        } catch (err) {
          errors.push(err as Error);
        }
      }
    }
    this._scopedDisposal.length = 0;

    if (!this._parent) {
      for (let i = this._singletonDisposal.length - 1; i >= 0; i--) {
        const entry = this._singletonDisposal[i];
        if (entry) {
          try {
            entry.dispose();
          } catch (err) {
            errors.push(err as Error);
          }
        }
      }
      this._singletonDisposal.length = 0;
    }

    this._disposed = true;

    if (errors.length > 0) {
      throw new AggregateDisposalError(errors);
    }
  }

  private _resolveWithContext<T>(token: ServiceToken<T>, context: ResolutionContext): T {
    this._ensureNotDisposed();

    const descriptor = this._descriptors.get(token.id);
    if (!descriptor) {
      throw new ServiceNotRegisteredError(token.id);
    }

    return this._resolveWithDescriptor(descriptor as ServiceDescriptor<T>, context);
  }

  private _resolveWithDescriptor<T>(
    descriptor: ServiceDescriptor<T>,
    context: ResolutionContext,
  ): T {
    context.enter(descriptor.token);

    try {
      switch (descriptor.scope) {
        case 'singleton':
          return this._resolveSingleton(descriptor, context);
        case 'scoped':
          return this._resolveScoped(descriptor, context);
        case 'transient':
          return this._resolveTransient(descriptor, context);
        default:
          throw new InvalidServiceDescriptorError(
            descriptor.token.id,
            `Unknown scope: ${descriptor.scope}`,
          );
      }
    } finally {
      context.exit();
    }
  }

  private _resolveSingleton<T>(
    descriptor: ServiceDescriptor<T>,
    context: ResolutionContext,
  ): T {
    if (this._singletonCache.has(descriptor.token.id)) {
      return this._singletonCache.get(descriptor.token.id) as T;
    }

    const provider = this._createContextProvider(context);
    const instance = descriptor.factory(provider);
    this._singletonCache.set(descriptor.token.id, instance);

    if (this._isDisposable(instance)) {
      this._singletonDisposal.push(instance);
    }

    return instance;
  }

  private _resolveScoped<T>(
    descriptor: ServiceDescriptor<T>,
    context: ResolutionContext,
  ): T {
    if (this._scopedCache.has(descriptor.token.id)) {
      return this._scopedCache.get(descriptor.token.id) as T;
    }

    const provider = this._createContextProvider(context);
    const instance = descriptor.factory(provider);
    this._scopedCache.set(descriptor.token.id, instance);

    if (this._isDisposable(instance)) {
      this._scopedDisposal.push(instance);
    }

    return instance;
  }

  private _resolveTransient<T>(
    descriptor: ServiceDescriptor<T>,
    context: ResolutionContext,
  ): T {
    const provider = this._createContextProvider(context);
    return descriptor.factory(provider);
  }

  private _createContextProvider(context: ResolutionContext): ServiceProvider {
    return {
      resolve: <T>(token: ServiceToken<T>): T => {
        return this._resolveWithContext(token, context);
      },
    };
  }

  private _ensureNotDisposed(): void {
    if (this._disposed) {
      throw new ContainerDisposedError();
    }
  }

  private _isDisposable(instance: unknown): instance is Disposable {
    return (
      typeof instance === 'object' &&
      instance !== null &&
      'dispose' in instance &&
      typeof (instance as Disposable).dispose === 'function'
    );
  }
}
