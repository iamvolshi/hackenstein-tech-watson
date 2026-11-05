export interface ConfigurationProvider {
  load(): Promise<Record<string, unknown>>;
}

export class InMemoryConfigurationProvider implements ConfigurationProvider {
  private readonly _values: Record<string, unknown>;

  constructor(values: Record<string, unknown>) {
    this._values = { ...values };
  }

  async load(): Promise<Record<string, unknown>> {
    return { ...this._values };
  }
}

export class EnvironmentConfigurationProvider implements ConfigurationProvider {
  private readonly _prefix: string;

  constructor(prefix: string) {
    this._prefix = prefix;
  }

  async load(): Promise<Record<string, unknown>> {
    const result: Record<string, unknown> = {};
    const prefixLen = this._prefix.length;

    for (const [key, value] of Object.entries(process.env)) {
      if (key.startsWith(this._prefix)) {
        const name = key.slice(prefixLen);
        result[name] = value;
      }
    }

    return result;
  }
}
