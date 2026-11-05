export interface Command<TPayload> {
  readonly type: string;
  readonly payload: Readonly<TPayload>;
}
