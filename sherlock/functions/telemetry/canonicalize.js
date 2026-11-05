function canonicalize(value) {
  if (value === null || value === undefined) {
    return 'null';
  }

  if (typeof value === 'boolean' || typeof value === 'number') {
    return String(value);
  }

  if (typeof value === 'string') {
    return JSON.stringify(value);
  }

  if (Array.isArray(value)) {
    const items = value.map(canonicalize);
    return '[' + items.join(',') + ']';
  }

  if (typeof value === 'object') {
    const keys = Object.keys(value).filter((k) => k !== 'signature' && k !== 'payloadHash');
    keys.sort();
    const pairs = keys.map((k) => {
      const encodedKey = JSON.stringify(k);
      const encodedValue = canonicalize(value[k]);
      return encodedKey + ':' + encodedValue;
    });
    return '{' + pairs.join(',') + '}';
  }

  return 'null';
}

module.exports = { canonicalize };
