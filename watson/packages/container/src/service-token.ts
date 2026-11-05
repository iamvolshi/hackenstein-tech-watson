declare const serviceTokenBrand: unique symbol;

export interface ServiceToken<T> {
  readonly id: string;
  readonly [serviceTokenBrand]: T;
}

export function createToken<T>(id: string): ServiceToken<T> {
  return { id } as ServiceToken<T>;
}
