import { randomUUID } from 'node:crypto';

export type CommandId = string & { readonly __brand: 'CommandId' };

export function createCommandId(): CommandId {
  return randomUUID() as CommandId;
}
