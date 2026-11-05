import type { ConfigurationProvider } from './configuration-provider.js';

export interface ConfigurationLayer {
  readonly id: string;
  readonly provider: ConfigurationProvider;
}

const isPlainObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' &&
  value !== null &&
  !Array.isArray(value);

export function mergeLayers(
  layers: readonly ConfigurationLayer[],
): Promise<Record<string, unknown>> {
  return layers.reduce(
    async (accPromise, layer) => {
      const acc = await accPromise;
      const values = await layer.provider.load();
      return mergeDeep(acc, values);
    },
    Promise.resolve({} as Record<string, unknown>),
  );
}

export function mergeDeep(
  base: Record<string, unknown>,
  override: Record<string, unknown>,
): Record<string, unknown> {
  const result: Record<string, unknown> = { ...base };

  for (const key of Object.keys(override)) {
    const val = override[key];

    if (val === undefined) {
      continue;
    }

    if (isPlainObject(val) && isPlainObject(result[key])) {
      result[key] = mergeDeep(
        result[key] as Record<string, unknown>,
        val,
      );
    } else {
      result[key] = val;
    }
  }

  return result;
}
