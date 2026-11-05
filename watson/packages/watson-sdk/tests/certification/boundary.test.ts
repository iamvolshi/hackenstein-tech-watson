import * as sdk from '../../src/index.js';

describe('SDK Module Boundary', () => {
  it('exports only WatsonClient at runtime', () => {
    expect(Object.keys(sdk)).toEqual(['WatsonClient']);
  });

  it('WatsonClient is a class', () => {
    expect(typeof sdk.WatsonClient).toBe('function');
  });

  it('WatsonClient has no own public properties (no leaked state)', () => {
    const client = new sdk.WatsonClient();
    const ownKeys = Reflect.ownKeys(client);
    const nonUnderscoreKeys = ownKeys.filter((k) => !k.toString().startsWith('_'));
    expect(nonUnderscoreKeys).toEqual([]);
  });

  it('each protocol operation is a function on the prototype', () => {
    const client = new sdk.WatsonClient();
    const proto = Object.getPrototypeOf(client);
    const ops = ['createInvestigation', 'submitEvidence', 'startInvestigation',
      'getStatus', 'getProgress', 'getResult', 'replayInvestigation',
      'cancelInvestigation', 'health'];
    for (const op of ops) {
      expect(typeof proto[op as keyof typeof proto]).toBe('function');
    }
  });
});
