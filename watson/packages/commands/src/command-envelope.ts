import type { CommandId } from './command-id.js';
import type { Command } from './command.js';

export interface CommandEnvelope<TPayload> {
  readonly command: Command<TPayload>;
  readonly id: CommandId;
  readonly timestamp: number;
  readonly correlationId: string;
  readonly causationId?: string;
}
