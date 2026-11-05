import {
  CommandRegistry,
  CommandHandler,
  DuplicateCommandHandlerError,
  UnknownCommandError,
} from '../src/index.js';

describe('registration', () => {
  it('registers and retrieves a handler', () => {
    const registry = new CommandRegistry();
    const handler: CommandHandler<string, string> = {
      async handle(command) { return command.payload; },
    };

    registry.register('test', handler);
    expect(registry.has('test')).toBe(true);
    expect(registry.registeredTypes).toContain('test');
  });

  it('retrieves a handler by command type', () => {
    const registry = new CommandRegistry();
    const handler: CommandHandler<string, string> = {
      async handle(command) { return command.payload; },
    };

    registry.register('greet', handler);
    const retrieved = registry.getHandler<string, string>('greet');
    expect(retrieved).toBe(handler);
  });

  it('rejects duplicate registrations', () => {
    const registry = new CommandRegistry();
    const handler: CommandHandler<string, string> = {
      async handle(command) { return command.payload; },
    };

    registry.register('dup', handler);
    expect(() => registry.register('dup', handler)).toThrow(DuplicateCommandHandlerError);
  });

  it('throws UnknownCommandError for missing handler', () => {
    const registry = new CommandRegistry();
    expect(() => registry.getHandler('missing')).toThrow(UnknownCommandError);
  });

  it('returns false for unknown type', () => {
    const registry = new CommandRegistry();
    expect(registry.has('nonexistent')).toBe(false);
  });

  it('lists registered types', () => {
    const registry = new CommandRegistry();
    const handler: CommandHandler<string, string> = {
      async handle(command) { return command.payload; },
    };

    registry.register('a', handler);
    registry.register('b', handler);
    registry.register('c', handler);

    expect(registry.registeredTypes).toEqual(['a', 'b', 'c']);
  });
});
