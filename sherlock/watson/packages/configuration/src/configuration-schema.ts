export interface ConfigurationSchema<T> {
  validate(values: unknown): T;
}
