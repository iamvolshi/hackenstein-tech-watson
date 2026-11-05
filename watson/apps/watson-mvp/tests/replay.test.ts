import { InvestigationProjection } from '@archetron/watson-investigations';
import { buildServices } from '../src/services.js';
import { runReplayDemo } from '../src/replay-demo.js';

describe('replay', () => {
  it('replay rebuilds identical projection', async () => {
    const logger = { info: jest.fn(), error: jest.fn(), warn: jest.fn(), debug: jest.fn(), trace: jest.fn(), fatal: jest.fn(), isLevelEnabled: () => true, withContext: () => logger };
    const services = buildServices(logger as never, {});

    const invId = (await services.commandDispatcher.dispatch(
      { type: 'investigation.create', payload: {} },
    )).value as string;

    await services.commandDispatcher.dispatch(
      { type: 'investigation.addEvidence', payload: { investigationId: invId as never, source: 'witness', content: 'Bob carried a backpack.' } },
    );
    await services.commandDispatcher.dispatch(
      { type: 'investigation.addEvidence', payload: { investigationId: invId as never, source: 'witness', content: 'Bob entered the building.' } },
    );
    await services.commandDispatcher.dispatch(
      { type: 'investigation.run', payload: { investigationId: invId as never } },
    );

    const original = services.projection.getById(invId as never)!;

    const freshProjection = await rebuildProjection(services);

    const rebuilt = freshProjection.getById(invId as never);
    expect(rebuilt).toBeDefined();
    expect(rebuilt!.status).toBe(original.status);
    expect(rebuilt!.result!.summary).toBe(original.result!.summary);
    expect(rebuilt!.result!.confidence).toBe(original.result!.confidence);
    expect(JSON.stringify(rebuilt!.claims)).toBe(JSON.stringify(original.claims));
    expect(JSON.stringify(rebuilt!.citations)).toBe(JSON.stringify(original.citations));
  });

  it('replay verification succeeds', async () => {
    const logger = { info: jest.fn(), error: jest.fn(), warn: jest.fn(), debug: jest.fn(), trace: jest.fn(), fatal: jest.fn(), isLevelEnabled: () => true, withContext: () => logger };
    const services = buildServices(logger as never, {});

    const invId = (await services.commandDispatcher.dispatch(
      { type: 'investigation.create', payload: {} },
    )).value as string;

    await services.commandDispatcher.dispatch(
      { type: 'investigation.addEvidence', payload: { investigationId: invId as never, source: 'witness', content: 'Test evidence.' } },
    );
    await services.commandDispatcher.dispatch(
      { type: 'investigation.run', payload: { investigationId: invId as never } },
    );

    const consoleSpy = jest.spyOn(console, 'log').mockImplementation();

    await runReplayDemo(
      services.eventStore,
      services.projection,
      services.replayEngine,
      logger as never,
    );

    const output = consoleSpy.mock.calls.map((c) => c[0]).join('\n');
    expect(output).toContain('Replay successful.');
    expect(output).toContain('Replay verified.');

    consoleSpy.mockRestore();
  });
});

async function rebuildProjection(services: ReturnType<typeof buildServices>) {
  const fresh = new InvestigationProjection();
  const events = await services.eventStore.loadAll();
  fresh.rebuild(events);
  return fresh;
}
