export interface CommandValidator<TPayload> {
  validate(payload: Readonly<TPayload>): void;
}
