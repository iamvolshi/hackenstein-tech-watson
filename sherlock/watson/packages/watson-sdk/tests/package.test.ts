import { WatsonClient } from '../src/index.js';

describe('@archetron/watson-sdk', () => {
  it('is a valid package', () => {
    const client = new WatsonClient();
    expect(client).toBeDefined();
    expect(client.health).toBeDefined();
    expect(client.createInvestigation).toBeDefined();
    expect(client.submitEvidence).toBeDefined();
    expect(client.startInvestigation).toBeDefined();
    expect(client.getStatus).toBeDefined();
    expect(client.getProgress).toBeDefined();
    expect(client.getResult).toBeDefined();
    expect(client.replayInvestigation).toBeDefined();
    expect(client.cancelInvestigation).toBeDefined();
  });
});
