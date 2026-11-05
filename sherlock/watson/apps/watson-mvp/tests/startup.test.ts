import { buildServices } from '../src/services.js';
import { bootstrap } from '../src/bootstrap.js';

describe('startup', () => {
  it('builds services without error', () => {
    const logger = { info: jest.fn(), error: jest.fn(), warn: jest.fn(), debug: jest.fn(), trace: jest.fn(), fatal: jest.fn(), isLevelEnabled: () => true, withContext: () => logger };
    const config = {};
    const services = buildServices(logger as never, config);
    expect(services.commandDispatcher).toBeDefined();
    expect(services.eventStore).toBeDefined();
    expect(services.projection).toBeDefined();
  });

  it('initializes projection from event store', async () => {
    const logger = { info: jest.fn(), error: jest.fn(), warn: jest.fn(), debug: jest.fn(), trace: jest.fn(), fatal: jest.fn(), isLevelEnabled: () => true, withContext: () => logger };
    const config = {};
    const services = buildServices(logger as never, config);

    await bootstrap(services);

    expect(services.projection.count).toBe(0);
  });
});
