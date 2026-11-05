import type { Command } from './command.js';
import type { CommandContext } from './command-context.js';

export interface CommandHandler<TPayload, TResult> {
  handle(command: Command<TPayload>, context: CommandContext): Promise<TResult>;
}
