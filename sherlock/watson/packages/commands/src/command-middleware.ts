import type { CommandEnvelope } from './command-envelope.js';
import type { CommandContext } from './command-context.js';

export interface CommandMiddleware {
  invoke(
    envelope: CommandEnvelope<unknown>,
    context: CommandContext,
    next: () => Promise<unknown>,
  ): Promise<unknown>;
}
