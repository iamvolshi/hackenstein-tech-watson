import { RuntimeBuilder } from '@archetron/watson-runtime';
import type { RuntimeService } from '@archetron/watson-runtime';
import type { Services } from './services.js';

export async function bootstrap(services: Services): Promise<void> {
  const { logger, projection, eventStore } = services;

  logger.info('Starting Watson MVP');

  const eventStoreService: RuntimeService = {
    id: 'event-store',
    initialize: async () => {
      logger.info('Event store initialized');
    },
    shutdown: async () => {
      logger.info('Event store shut down');
    },
  };

  const projectionService: RuntimeService = {
    id: 'projection',
    initialize: async () => {
      const events = await eventStore.loadAll();
      projection.rebuild(events);
      logger.info(`Projection initialized: ${projection.count} investigations`);
    },
    shutdown: async () => {
      projection.clear();
      logger.info('Projection cleared');
    },
  };

  const runtime = new RuntimeBuilder()
    .withLogger(logger)
    .withConfiguration(services.config)
    .withEnvironment('production')
    .withRuntimeVersion('0.0.0')
    .withService(eventStoreService)
    .withService(projectionService)
    .build();

  await runtime.start();
  logger.info(`Watson MVP ready (runtime: ${runtime.context.runtimeId})`);
}
