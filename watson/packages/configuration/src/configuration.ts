export interface Configuration<T> {
  readonly values: Readonly<T>;
}

export function createConfiguration<T>(values: T): Configuration<T> {
  return { values } as Configuration<T>;
}
