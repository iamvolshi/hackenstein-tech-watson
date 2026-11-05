const crypto = require('crypto');
const { canonicalize } = require('./canonicalize');

function sha256(input) {
  return crypto.createHash('sha256').update(Buffer.from(input, 'utf-8')).digest('hex');
}

function computePayloadHash(payload) {
  const canonical = canonicalize(payload);
  return 'sha256:' + sha256(canonical);
}

function timingSafeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  const bufA = Buffer.from(a, 'utf-8');
  const bufB = Buffer.from(b, 'utf-8');
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

module.exports = { sha256, computePayloadHash, timingSafeEqual };
