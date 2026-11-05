import { buildServices } from '../src/services.js';
import { InvestigationStatus } from '@archetron/watson-investigations';

describe('application', () => {
  it('full flow: create, add evidence, run, verify result', async () => {
    const logger = { info: jest.fn(), error: jest.fn(), warn: jest.fn(), debug: jest.fn(), trace: jest.fn(), fatal: jest.fn(), isLevelEnabled: () => true, withContext: () => logger };
    const services = buildServices(logger as never, {});

    const createResult = await services.commandDispatcher.dispatch(
      { type: 'investigation.create', payload: {} },
    );
    expect(createResult.success).toBe(true);
    const invId = createResult.value as string;

    let inv = services.projection.getById(invId as never)!;
    expect(inv.status).toBe(InvestigationStatus.Created);

    await services.commandDispatcher.dispatch(
      { type: 'investigation.addEvidence', payload: { investigationId: invId as never, source: 'witness', content: 'Bob carried a backpack.' } },
    );
    await services.commandDispatcher.dispatch(
      { type: 'investigation.addEvidence', payload: { investigationId: invId as never, source: 'witness', content: 'Bob entered the building.' } },
    );

    inv = services.projection.getById(invId as never)!;
    expect(inv.status).toBe(InvestigationStatus.Ready);
    expect(inv.evidence).toHaveLength(2);

    const runResult = await services.commandDispatcher.dispatch(
      { type: 'investigation.run', payload: { investigationId: invId as never } },
    );
    expect(runResult.success).toBe(true);

    inv = services.projection.getById(invId as never)!;
    expect(inv.status).toBe(InvestigationStatus.Completed);

    expect(inv.claims).toBeDefined();
    expect(inv.claims!.length).toBe(2);
    expect(inv.citations).toBeDefined();
    expect(inv.citations!.length).toBe(2);
    expect(inv.result).toBeDefined();
    expect(inv.result!.summary).toBeTruthy();
    expect(inv.result!.confidence).toBeGreaterThan(0);
  });
});
