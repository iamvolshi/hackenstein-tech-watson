const crypto = require('crypto');
const { canonicalize } = require('./canonicalize');

function signEvent(unsignedEvent, privateKeyPem) {
  const canonical = canonicalize(unsignedEvent);
  const signature = crypto.sign(null, Buffer.from(canonical, 'utf-8'), privateKeyPem);
  return signature.toString('base64');
}

function verifySignature(unsignedEvent, signatureBase64, publicKeyPem) {
  const canonical = canonicalize(unsignedEvent);
  const signature = Buffer.from(signatureBase64, 'base64');
  return crypto.verify(null, Buffer.from(canonical, 'utf-8'), publicKeyPem, signature);
}

module.exports = { signEvent, verifySignature };
