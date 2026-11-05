import type { RuntimeContext } from './runtime-context.js';

export interface RuntimeService {
  readonly id: string;

  initialize(context: RuntimeContext): Promise<void>;

  shutdown(): Promise<void>;
}
