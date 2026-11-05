const crypto = require('crypto');
const { signEvent, verifySignature } = require('../../telemetry/signing');
const { generateDevKeyPair } = require('../../telemetry/configuration');

describe('Telemetry Signing', () => {
  let keyPair;

  beforeAll(() => {
    keyPair = generateDevKeyPair();
  });

  test('signEvent produces a base64 signature', () => {
    const event = { eventId: 'evt_001', eventType: 'test.event' };
    const signature = signEvent(event, keyPair.privateKey);
    expect(signature).toMatch(/^[A-Za-z0-9+/=]+$/);
  });

  test('verifySignature returns true for valid signature', () => {
    const event = { eventId: 'evt_001', eventType: 'test.event' };
    const signature = signEvent(event, keyPair.privateKey);
    const isValid = verifySignature(event, signature, keyPair.publicKey);
    expect(isValid).toBe(true);
  });

  test('verifySignature returns false for tampered event', () => {
    const event = { eventId: 'evt_001', eventType: 'test.event' };
    const signature = signEvent(event, keyPair.privateKey);
    const tampered = { ...event, eventType: 'tampered.event' };
    const isValid = verifySignature(tampered, signature, keyPair.publicKey);
    expect(isValid).toBe(false);
  });

  test('verifySignature returns false for tampered signature', () => {
    const event = { eventId: 'evt_001', eventType: 'test.event' };
    const signature = signEvent(event, keyPair.privateKey);
    const sigBuf = Buffer.from(signature, 'base64');
    sigBuf[sigBuf.length - 1] ^= 0xFF; // XOR last byte, always produces a different signature
    const tamperedSig = sigBuf.toString('base64');
    const isValid = verifySignature(event, tamperedSig, keyPair.publicKey);
    expect(isValid).toBe(false);
  });

  test('produces deterministic signature for same event', () => {
    const event = { eventId: 'evt_001', eventType: 'test.event' };
    const sig1 = signEvent(event, keyPair.privateKey);
    const sig2 = signEvent(event, keyPair.privateKey);
    expect(sig1).toBe(sig2);
  });
});
