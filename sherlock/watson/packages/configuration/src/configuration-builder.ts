import type { ConfigurationProvider } from './configuration-provider.js';
import type { ConfigurationSchema } from './configuration-schema.js';
import type { ConfigurationLayer } from './configuration-layer.js';
import type { Configuration } from './configuration.js';
import { mergeLayers } from './configuration-layer.js';
import { deepFreeze } from './deep-freeze.js';
import {
  DuplicateLayerError,
  InvalidConfigurationError,
  ConfigurationProviderError,
} from './configuration-errors.js';

export class ConfigurationBuilder {
  private readonly _layers: ConfigurationLayer[] = [];
  private _schema: ConfigurationSchema<unknown> | null = null;

  addLayer(
    id: string,
    provider: ConfigurationProvider,
  ): ConfigurationBuilder {
    if (this._layers.some((l) => l.id === id)) {
      throw new DuplicateLayerError(id);
    }

    this._layers.push({ id, provider });
    return this;
  }

  setSchema<T>(schema: ConfigurationSchema<T>): ConfigurationBuilder {
    this._schema = schema as ConfigurationSchema<unknown>;
    return this;
  }

  async build<T>(): Promise<Configuration<T>> {
    if (!this._schema) {
      throw new InvalidConfigurationError(
        'Schema is required before building configuration',
      );
    }

    let merged: Record<string, unknown>;

    try {
      merged = await mergeLayers(this._layers);
    } catch (err) {
      const providerErr = err as { providerId?: string; message?: string };
      const id = providerErr.providerId ?? 'unknown';
      throw new ConfigurationProviderError(
        id,
        (err as Error).message,
        err,
      );
    }

    const validated = this._schema.validate(merged) as T;

    return Object.freeze({
      values: deepFreeze(validated) as Readonly<T>,
    }) as Configuration<T>;
  }
}
